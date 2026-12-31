"""Validate the portable official transport check and malformed queue rejection."""
import os
from pathlib import Path
from struct import pack
import sys
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import wire


class Wire(unittest.TestCase):
    def test_receipt(self):
        result = wire.replay.parse(wire.replay.regular(root/'docs/wire.json'))
        wire.verify(result)
        for key in result:
            with self.subTest(key=key),self.assertRaises(ValueError):
                wire.verify(dict(result,**{key:None}))

    def test_queue(self):
        def send(q):
            return wire.check_reply(q,lambda a:a)
        one = [0.]*13+[-0.]
        stream,n = send(dict(end=False,actions=[one]))
        self.assertEqual(n,1)
        self.assertEqual(stream,pack('<Q?14d',1,False,*one))
        for q in (dict(end=True,actions=[one]),dict(end=False,actions=[]),
                  dict(end=False,actions=[one[:13]]),dict(end=False,actions=[[float('nan')]*14]),
                  dict(end=0,actions=[one]),dict(end=False,actions=[one],other=True)):
            with self.assertRaises(ValueError):
                send(q)

    def test_child_process(self):
        strip = ('RGB_TRACE','PYTHONPYCACHEPREFIX','UV_PROJECT_ENVIRONMENT','VIRTUAL_ENV','EVAL_NUM')
        with patch.dict(os.environ,dict.fromkeys(strip,'dummy')):
            env = wire.environment()
            self.assertFalse(set(strip) & env.keys())
            self.assertEqual(env['UV_OFFLINE'],'1')
            self.assertIn('127.0.0.1',env['NO_PROXY'].split(','))
            self.assertTrue(set(strip)<=os.environ.keys())


if __name__=='__main__':
    unittest.main()
