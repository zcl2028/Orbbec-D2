import hashlib
import importlib.util
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('d2_package',Path(__file__).resolve().parents[1]/'package.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class PackageTest(unittest.TestCase):
    def test_reject_unpinned_driver(self):
        with self.assertRaises(ValueError):
            module.patch_driver(b'unknown binary')
        with self.assertRaises(ValueError):
            module.patch_driver(b'unknown binary',astra_x64=True)

    def test_only_expected_pid_changes(self):
        for x64,table,count,machine,digests in [
            (False,0xf9dc0,45,183,module.SHA256),
            (True,0x102e40,44,62,module.X64_SHA256),
        ]:
            with self.subTest(x64=x64):
                data=bytearray(table+4*count)
                data[:6]=b'\x7fELF\x02\x01'
                struct.pack_into('<H',data,18,machine)
                for i in range(count):
                    struct.pack_into('<HH',data,table+4*i,0x2bc5,0x0300+i)
                key='OpenNI2/Drivers/liborbbec.so'
                with patch.dict(digests,{key:hashlib.sha256(data).hexdigest()}):
                    actual=module.patch_driver(bytes(data),astra_x64=x64)
                struct.pack_into('<H',data,table+2,0x060d)
                self.assertEqual(actual,data)

    def test_wrong_source_creates_no_output(self):
        root=Path('/unused-d2-test')
        with patch.object(Path,'resolve',return_value=root/'source'), \
             patch.object(Path,'is_symlink',return_value=False), \
             patch.object(Path,'read_bytes',return_value=b'wrong'), \
             patch.object(Path,'mkdir') as mkdir:
            with self.assertRaises(ValueError):
                module.create(root/'source',root/'output')
            mkdir.assert_not_called()

if __name__=='__main__':
    unittest.main()
