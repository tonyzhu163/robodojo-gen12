"""Check clean opening plans through the actual XPolicyLab client and server.

This optional CPU diagnostic requires a fresh install of the pinned release
inside the trusted official checkout. No simulator, score or external service.
Pass --archive and --dojo to exercise the local transport, otherwise only
check the portable hashes against the packaged source.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys
import tempfile

import first_plan
import replay
from replay import require

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    'scripts/robodojo.sh':'411f17520d2c69df304a582f589b0fd13b2a48429fc5b1a029589f2b453b293b',
    'XPolicyLab/client_server/ws/model_server.py':'7e37608a60a037ce92243b8c7b759051774d615e629aaa92af0adacff5f9b58f',
    'XPolicyLab/client_server/ws/model_client.py':'4d6e225ae5f577d862366350dca8742e91dd9527d6e76b8b2a6d48c991212d67',
    'XPolicyLab/utils/process_data.py':'6c0b7d83ee5861499aeac01406206127b297a6d002f8c1949fae3b23a9942b81',
}
SOURCE = 'c31c613c5092d263909498bce5927557532acf67040265dfc12d2401ec5b740a'
FREEZE = 'fce00c8fb861207ece539e18923495cba419de1a0291234f2321a432cb9ef325'
CORPUS = '3e4ae539db183090938d356e567f5241f27d0e2918205e71a7def01ddb2f3127'
QUEUES = 'cab66c64ee4487ecfa3cf9b020cf5c838bf760d404cbe67904fe36f817d2b556'


def digest(path):
    return sha256(replay.regular(path)).hexdigest()


def environment():
    env = os.environ.copy()
    for name in ['PYTHONPATH','PYTHONPYCACHEPREFIX','RGB_TRACE','VIRTUAL_ENV',
                 'UV_PROJECT_ENVIRONMENT','EVAL_NUM']:
        env.pop(name,None)
    env.update(UV_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',NO_PROXY='127.0.0.1,localhost',
               no_proxy='127.0.0.1,localhost')
    return env


def preflight(root):
    for path,expected in PINS.items():
        require(digest(root/path)==expected,'different official source: '+path)
    package = root/'XPolicyLab/policy/RGBCode'
    require(digest(package/'freeze.json')==FREEZE,'wrong installed manifest')
    pin = json.loads((package/'freeze.json').read_bytes())
    require(all(digest(package/k)==v for k,v in pin['files'].items()),'installed file mismatch')
    for task in sorted(replay.CLEAN):
        cmd = ['bash','scripts/robodojo.sh','eval','--policy-dir','XPolicyLab/policy/RGBCode',
               '--task',task,'--ckpt',pin['checkpoint'],'--policy-env','uv',
               '--env-cfg','arx_x5','--action-type','joint','--eval-num','20','--seed','0','--dry-run']
        out = subprocess.check_output(cmd,cwd=root,env=environment(),text=True,timeout=15)
        require('dry-run:' in out and 'eval_num=20' in out
                and out.rstrip().endswith(f" {task} {pin['checkpoint']} arx_x5 joint 0 0 0 uv RoboDojo"),
                'wrong launcher arguments')
    return package,pin['checkpoint']


@contextmanager
def connection(package,checkpoint):
    from client_server.ws.model_client import WsModelClient
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    cmd = ['bash','setup_eval_policy_server.sh','RoboDojo',sorted(replay.CLEAN)[0],
           checkpoint,'arx_x5','joint','0','0','uv',str(port),'127.0.0.1']
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(cmd,cwd=package,env=environment(),start_new_session=True,
                                stdout=log,stderr=subprocess.STDOUT)
        try:
            with WsModelClient(url=f'ws://127.0.0.1:{port}',evaluation_id='openings',
                               trial_id='clean',max_connect_seconds=90,connect_retry_delay_s=1,
                               request_timeout_s=60) as client:
                require(proc.poll() is None,'server did not start')
                yield client
        except Exception:
            log.seek(0)
            print(log.read().decode(errors='replace')[-1600:],file=sys.stderr)
            raise
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()


def check_reply(reply,convert):
    require(reply.keys()=={'end','actions'} and reply['end'] is False,'unexpected end')
    actions = reply['actions']
    require(isinstance(actions,list) and actions,'missing queue')
    rows = [convert(action) for action in actions]
    block = replay.commands(rows,True)
    return struct.pack('<Q?',len(rows),False)+block,len(rows)


def measure(archive,dojo):
    entries,_ = first_plan.inventory(archive,CORPUS)
    package,name = preflight(dojo)
    sys.path[:0] = [str(dojo.resolve()),str((dojo/'XPolicyLab').resolve())]
    from XPolicyLab.utils.process_data import get_robot_action_dim_info, pack_robot_state
    dims = get_robot_action_dim_info('arx_x5')
    def convert(action):
        return pack_robot_state({'state':action},'joint',dims)
    stream = sha256()
    rows = calls = batches = 0
    with connection(package,name) as client:
        for start in range(0,len(entries),10):
            batch = entries[start:start+10]
            frames = [dict(rgb=replay.frame(folder,item),instruction=item['instruction'])
                      for folder,item in batch]
            client.call('reset')
            batches += 1
            lanes = [bytearray() for _ in batch]
            for _ in range(2):
                replies = client.call('decide',obs=frames)
                for dest,reply in zip(lanes,replies,strict=True):
                    block,n = check_reply(reply,convert)
                    dest.extend(block)
                    rows += n
                    calls += 1
            for lane in lanes:
                stream.update(lane)
    return dict(policy=SOURCE,freeze=FREEZE,corpus=CORPUS,output=stream.hexdigest(),
                batches=batches,views=len(entries),calls=calls,rows=rows,
                dry_runs=len(replay.CLEAN),pins=PINS)


def verify(result):
    require(digest(ROOT/'official/freeze.json')==FREEZE
            and digest(ROOT/'official/RGBCode/policy.py')==SOURCE,'different deployment')
    require(result==dict(policy=SOURCE,freeze=FREEZE,corpus=CORPUS,output=QUEUES,batches=24,
                         views=240,calls=480,rows=9400,dry_runs=12,pins=PINS),'wire comparison mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dojo',type=Path)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--export',action='store_true')
    args = parser.parse_args()
    if bool(args.archive)!=bool(args.dojo) or args.export and not args.archive:
        parser.error('rerun with --archive and --dojo together')
    dest = ROOT/'docs/wire.json'
    if args.archive:
        result = measure(args.archive,args.dojo)
        verify(result)
        if args.export:
            dest.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    verify(replay.parse(replay.regular(dest)))
    verb = 'Replayed' if args.archive else 'Verified the saved receipt for'
    print(verb,'24 batches, 240 clean views, 480 decisions and 9400 rows')


if __name__=='__main__':
    main()
