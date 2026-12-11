"""Little-endian byte-addressable Data Memory and Instruction Memory."""

from __future__ import annotations

from typing import Dict, List, Optional

from core.instruction import Instruction
from core.isa import INSTRUCTION_SIZE, to_signed32, to_unsigned32


class MemoryAccessError(Exception):
    """Raised on out-of-bounds or misaligned data memory accesses."""


class DataMemory:
    """Byte-addressable little-endian 32-bit word-aligned data memory."""

    def __init__(
        self,
        size_bytes: int = 4096,
        initial_words: Optional[Dict[int, int]] = None,
    ) -> None:
        if size_bytes <= 0 or size_bytes % 4 != 0:
            raise ValueError("Data memory size must be a positive multiple of 4 bytes.")
        self.size_bytes = size_bytes
        self._bytes = bytearray(size_bytes)
        if initial_words:
            for addr, val in initial_words.items():
                self.write_word(addr, val)

    def validate_word_address(self, address: int) -> None:
        if address < 0 or address + 4 > self.size_bytes:
            raise MemoryAccessError(
                f"Memory address 0x{address & 0xFFFFFFFF:08X} ({address}) out of bounds "
                f"[0x00000000, 0x{self.size_bytes - 4:08X}]."
            )
        if address % 4 != 0:
            raise MemoryAccessError(
                f"Misaligned 32-bit memory access at address 0x{address:08X} ({address}); "
                "address must be a multiple of 4."
            )

    def read_word(self, address: int) -> int:
        self.validate_word_address(address)
        return int.from_bytes(self._bytes[address : address + 4], byteorder="little", signed=False)

    def write_word(self, address: int, value: int) -> int:
        """Write a 32-bit word in little-endian order and return the previous word."""
        self.validate_word_address(address)
        old = self.read_word(address)
        wrapped = to_unsigned32(value)
        self._bytes[address : address + 4] = wrapped.to_bytes(4, byteorder="little", signed=False)
        return old

    def snapshot_nonzero_words(self) -> Dict[int, int]:
        """Return sparse dict of {word_address: unsigned_32bit_value} for all non-zero words."""
        out: Dict[int, int] = {}
        for addr in range(0, self.size_bytes, 4):
            w = int.from_bytes(self._bytes[addr : addr + 4], byteorder="little", signed=False)
            if w != 0:
                out[addr] = w
        return out

    def restore_from_words(self, words: Dict[int, int]) -> None:
        self._bytes = bytearray(self.size_bytes)
        for addr, val in words.items():
            self.write_word(addr, val)

    def reset(self, initial_words: Optional[Dict[int, int]] = None) -> None:
        self._bytes = bytearray(self.size_bytes)
        if initial_words:
            for addr, val in initial_words.items():
                self.write_word(addr, val)

    def to_word_view(
        self,
        prev_words: Optional[Dict[int, int]] = None,
        max_words: int = 128,
    ) -> List[Dict[str, object]]:
        """Return non-zero words plus first 16 words for compact inspector display."""
        addrs = set(range(0, min(64, self.size_bytes), 4))
        for addr in range(0, self.size_bytes, 4):
            w = int.from_bytes(self._bytes[addr : addr + 4], byteorder="little", signed=False)
            if w != 0 or (prev_words and prev_words.get(addr, 0) != 0):
                addrs.add(addr)
        sorted_addrs = sorted(addrs)[:max_words]
        rows: List[Dict[str, object]] = []
        for addr in sorted_addrs:
            val = self.read_word(addr)
            b = self._bytes[addr : addr + 4]
            changed = prev_words is not None and prev_words.get(addr, 0) != val
            rows.append(
                {
                    "address": addr,
                    "address_hex": f"0x{addr:08X}",
                    "unsigned": val,
                    "signed": to_signed32(val),
                    "hex": f"0x{val:08X}",
                    "bytes_le": " ".join(f"{x:02X}" for x in b),
                    "changed": changed,
                }
            )
        return rows


class InstructionMemory:
    """Read-only 4-byte-indexed instruction memory."""

    def __init__(self, instructions: List[Instruction]) -> None:
        self._instructions: Dict[int, Instruction] = {
            instr.address: instr for instr in instructions
        }
        self._ordered = list(instructions)

    def fetch(self, pc: int) -> Optional[Instruction]:
        if pc % INSTRUCTION_SIZE != 0:
            return None
        return self._instructions.get(pc)

    @property
    def instructions(self) -> List[Instruction]:
        return list(self._ordered)

    @property
    def end_address(self) -> int:
        if not self._ordered:
            return 0
        return self._ordered[-1].address + INSTRUCTION_SIZE

    def __len__(self) -> int:
        return len(self._ordered)
