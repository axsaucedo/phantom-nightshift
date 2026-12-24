"""A ph daemon of our own. Every call to ph in this spike goes through here.

The spike runs inside the owner's ph, so nothing is taken over from our own environment: a PH_SOCK or
PH_PANE that slipped through would reach his daemon and move what he looks at."""
import base64, json, os, shutil, signal, socket, struct, subprocess, threading, time

REAL_HOME = os.path.expanduser('~')
PH = REAL_HOME + '/.local/bin/ph'
PATIENCE = 90  # seconds; the machine is loaded, so a wait is generous and never a verdict on speed


class Ph:
    def __init__(self):
        self.dir = f'{REAL_HOME}/.ph-conductor-{os.getpid()}'
        self.sock = self.dir + '/ph.sock'
        os.mkdir(self.dir, 0o700)
        for d in ('home', 'claude', 'codex', 'stores'):
            os.mkdir(f'{self.dir}/{d}')
        self.env = {
            'PH_SOCK': self.sock, 'PH_DIR': self.dir, 'PH_DEFAULT_CMD': '/bin/sh', 'SHELL': '/bin/sh',
            'PATH': '/usr/bin:/bin', 'HOME': self.dir + '/home', 'LANG': 'en_US.UTF-8',
            'CLAUDE_CONFIG_DIR': self.dir + '/claude', 'CODEX_HOME': self.dir + '/codex',
            'PH_STORES': self.dir + '/stores', 'PH_AWAKE_DRY': self.dir + '/awake',
        }
        self.daemon = None

    def guard(self):
        s = self.env['PH_SOCK']
        if s != self.sock or not s.startswith(REAL_HOME + '/.ph-conductor-') or 'PH_PANE' in self.env:
            raise SystemExit('refused: not our own socket')

    def __enter__(self):
        self.guard()
        try:
            self.daemon = subprocess.Popen(
                [PH, 'daemon', self.sock, self.dir + '/layout.json', self.dir + '/log.jsonl'], env=self.env,
                cwd=self.dir, stdin=subprocess.DEVNULL, stdout=open(self.dir + '/daemon.log', 'w'), stderr=subprocess.STDOUT)
            until(self.answers, 'the daemon answers')
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        pids = []
        try:
            pids = [p['pid'] for t in self.state()['tabs'] for p in t['panes'] if p['pid']]
        except Exception:
            pass
        if self.daemon and self.daemon.poll() is None:
            self.daemon.terminate()
            try:
                self.daemon.wait(PATIENCE)
            except subprocess.TimeoutExpired:
                self.daemon.kill()
                self.daemon.wait()
        for pid in pids:  # only programs that our daemon said it started
            if alive(pid):
                os.kill(pid, signal.SIGKILL)
        shutil.rmtree(self.dir, ignore_errors=True)

    def answers(self):
        if self.daemon.poll() is not None:
            raise RuntimeError('the daemon ended: ' + open(self.dir + '/daemon.log').read())
        try:
            return self.request(op='version')['ok']
        except OSError:
            return False

    def run(self, *args, ok=True):
        self.guard()
        r = subprocess.run([PH, *args], env=self.env, cwd=self.dir, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=PATIENCE * 2)
        if ok and r.returncode:
            raise RuntimeError(f'ph {args}: {r.stderr or r.stdout}')
        return r.stdout.strip('\n')

    def connect(self, **req):
        self.guard()
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(PATIENCE)
        s.connect(self.sock)
        body = json.dumps({'v': 4, **req}).encode()
        s.sendall(b'J' + struct.pack('>I', len(body)) + body)
        return s

    def request(self, **req):
        with self.connect(**req) as s:
            r = json.loads(frame(s)[1])
        if not r['ok']:
            raise RuntimeError(f"{req['op']}: {r.get('err')}")
        return r

    def attach(self, cols, rows):
        """A client that draws the window, as the owner's terminal does; what it gets is thrown away."""
        s = self.connect(op='ui', cols=cols, rows=rows, cwd=self.dir)
        s.settimeout(None)

        def drain():
            try:
                while s.recv(65536):
                    pass
            except OSError:
                pass
        threading.Thread(target=drain, daemon=True).start()
        return s

    def state(self):
        return json.loads(self.request(op='state')['text'])

    def pane(self, name):
        return next((p for t in self.state()['tabs'] for p in t['panes'] if p['name'] == name), None)

    def ls(self, name):
        return next((p for p in json.loads(self.run('ls', '--json')) if p['pane'] == name), None)

    def read(self, name):
        """The rows as ph read gives them."""
        return json.loads(self.run('read', name, '--json'))['text'].split('\n')

    def redraw(self, name):
        """The bytes that recreate the pane, with its colours."""
        return base64.b64decode(self.request(op='redraw', pane=name)['data'])


def frame(s):
    def take(n):
        b = b''
        while len(b) < n:
            c = s.recv(n - len(b))
            if not c:
                raise OSError('closed')
            b += c
        return b
    h = take(5)
    return h[:1], take(struct.unpack('>I', h[1:])[0])


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def until(fn, what, patience=PATIENCE):
    end = time.monotonic() + patience
    while time.monotonic() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.03)
    raise TimeoutError('never: ' + what)
