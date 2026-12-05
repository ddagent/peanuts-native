"""dmsh_build.vertex_ab: a vertex shader in two parts (VertexA, VertexB), with VertexB right after VertexA or after a 0x100-aligned constant segment
(Assassin's Creed Revelations: VertexB's header at control +0x700 plus 0x130). The function is taken from the file's source, since importing
dmsh_build.py reads its command line and a game profile."""
import ast
from pathlib import Path
import struct
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
SRC = (REPO / 'dm/gfx/tools/dmsh_build.py').read_text(encoding='utf-8')
_fn = next(n for n in ast.parse(SRC).body if isinstance(n, ast.FunctionDef) and n.name == 'vertex_ab')
_ns = {'struct': struct, 'sys': sys}
exec(compile(ast.Module(body=[_fn], type_ignores=[]), 'dmsh_build.py', 'exec'), _ns)
vertex_ab = _ns['vertex_ab']

A_LEN = B_LEN = 0x50 + 32   # an SPH (0x50 bytes) and one group of three instructions


def shader(gap, tail=b'', fill=b'\xab'):
    """(code, ctl) of a two-part vertex shader: VertexA at +0x30, VertexB's 0x30-byte header at c700 + gap (the gap filled with fill), then tail"""
    a_end = 0x30 + A_LEN
    c700, b_sph = a_end, a_end + gap + 0x30
    code = bytearray(b_sph + B_LEN)
    code[:4] = bytes.fromhex('78563412')
    struct.pack_into('<I', code, 0x30, 1)                    # VertexA's SPH: shader type 0
    code[a_end:a_end + gap] = fill * gap                      # the constant segment between the parts
    struct.pack_into('<I', code, b_sph, 1 | 1 << 10)         # VertexB's SPH: shader type 1
    ctl = bytearray(0x760)
    struct.pack_into('<I', ctl, 0x700, c700)
    struct.pack_into('<6I', ctl, 0x748, 0x30, A_LEN, 0, b_sph, B_LEN, 0)
    return bytes(code) + tail, bytes(ctl)


class VertexAB(unittest.TestCase):
    def test_vertex_b_right_after_vertex_a(self):
        code, ctl = shader(0, tail=b'\x01\x02')
        merged, c1 = vertex_ab('k', code, ctl)
        self.assertEqual(len(merged), 0x30 + 0x50 + 32 + 32)
        self.assertEqual(c1, b'\x01\x02')

    def test_constant_segment_between_the_parts_is_c1(self):
        code, ctl = shader(0x100)
        merged, c1 = vertex_ab('k', code, ctl)
        self.assertEqual(len(merged), 0x30 + 0x50 + 32 + 32)
        self.assertEqual(c1, b'\xab' * 0x100)

    def test_bytes_after_vertex_b_are_c1_when_the_segment_is_zero(self):
        code, ctl = shader(0x100, tail=b'\x05' * 16, fill=b'\0')
        self.assertEqual(vertex_ab('k', code, ctl)[1], b'\x05' * 16)

    def test_segment_is_c1_when_only_zeros_follow_vertex_b(self):
        code, ctl = shader(0x100, tail=b'\0' * 0x40)
        self.assertEqual(vertex_ab('k', code, ctl)[1], b'\xab' * 0x100)

    def test_constants_in_both_places_stop_the_build(self):
        code, ctl = shader(0x100, tail=b'\x05' * 16)
        with self.assertRaises(SystemExit) as stop:
            vertex_ab('k', code, ctl)
        self.assertIn('both between VertexA and VertexB', str(stop.exception))

    def test_segment_not_a_multiple_of_0x100_stops_the_build(self):
        code, ctl = shader(0x80)
        with self.assertRaises(SystemExit):
            vertex_ab('k', code, ctl)


if __name__ == '__main__':
    unittest.main()
