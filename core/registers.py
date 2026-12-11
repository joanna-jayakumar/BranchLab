"""32-register general-purpose Register File with hardwired R0 = 0."""

from __future__ import annotations

from typing import Dict, List, Optional

from core.isa import NUM_REGISTERS, to_signed32, to_unsigned32


class RegisterFile:
    """32 x 32-bit general-purpose register file. R0 is permanently fixed at 0."""

    def __init__(self, initial_values: Optional[Dict[int, int]] = None) -> None:
        self._regs: List[int] = [0] * NUM_REGISTERS
        if initial_values:
            for reg_idx, value in initial_values.items():
                self.write(reg_idx, value)

    def read(self, index: int) -> int:
        self._validate_index(index)
        if index == 0:
            return 0
        return self._regs[index]

    def write(self, index: int, value: int) -> bool:
        """Write a 32-bit value to R[index]. Returns True if register changed."""
        self._validate_index(index)
        if index == 0:
            return False
        wrapped = to_unsigned32(value)
        changed = self._regs[index] != wrapped
        self._regs[index] = wrapped
        return changed

    def snapshot(self) -> List[int]:
        return list(self._regs)

    def restore(self, values: List[int]) -> None:
        if len(values) != NUM_REGISTERS:
            raise ValueError(f"Expected {NUM_REGISTERS} register values, got {len(values)}")
        self._regs = [to_unsigned32(v) for v in values]
        self._regs[0] = 0

    def reset(self, initial_values: Optional[Dict[int, int]] = None) -> None:
        self._regs = [0] * NUM_REGISTERS
        if initial_values:
            for reg_idx, value in initial_values.items():
                self.write(reg_idx, value)

    def to_detailed_list(self, prev_values: Optional[List[int]] = None) -> List[Dict[str, object]]:
        """Serialize all 32 registers with unsigned, signed, hex, binary, and changed flags."""
        out: List[Dict[str, object]] = []
        for idx, val in enumerate(self._regs):
            changed = prev_values is not None and prev_values[idx] != val
            out.append(
                {
                    "index": idx,
                    "name": f"R{idx}",
                    "unsigned": val,
                    "signed": to_signed32(val),
                    "hex": f"0x{val:08X}",
                    "binary": f"{val:032b}",
                    "changed": changed,
                }
            )
        return out

    @staticmethod
    def _validate_index(index: int) -> None:
        if not isinstance(index, int) or not (0 <= index < NUM_REGISTERS):
            raise ValueError(f"Invalid register index: {index} (must be 0..{NUM_REGISTERS - 1})")
