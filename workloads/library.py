"""22 documented deterministic assembly workloads covering all CPU, hazard, and branch concepts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Workload:
    id: str
    number: int
    title: str
    category: str
    description: str
    source: str
    expected_registers: Dict[int, int]
    expected_memory: Dict[int, int] = field(default_factory=dict)
    initial_registers: Dict[int, int] = field(default_factory=dict)
    initial_memory: Dict[int, int] = field(default_factory=dict)
    concepts: List[str] = field(default_factory=list)
    expected_branch_behaviour: str = ""
    suggested_experiments: List[str] = field(default_factory=list)
    seed: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "number": self.number,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "source": self.source,
            "expected_registers": {f"R{k}": v for k, v in self.expected_registers.items()},
            "expected_memory": {f"0x{k:08X}": v for k, v in self.expected_memory.items()},
            "initial_registers": {str(k): v for k, v in self.initial_registers.items()},
            "initial_memory": {str(k): v for k, v in self.initial_memory.items()},
            "concepts": self.concepts,
            "expected_branch_behaviour": self.expected_branch_behaviour,
            "suggested_experiments": self.suggested_experiments,
            "seed": self.seed,
        }


WORKLOADS: List[Workload] = [
    Workload(
        id="w01_basic_arithmetic",
        number=1,
        title="01. Basic Arithmetic & Logic",
        category="Core ISA",
        description="Exercises ADD, ADDI, SUB, SUBI, MUL, AND, OR, XOR, NOT, SLL, and SRL with R0 protection.",
        source="""# 01. Basic Arithmetic & Logic
ADDI R1, R0, 12
ADDI R2, R0, 5
ADD  R3, R1, R2      # R3 = 17
SUB  R4, R1, R2      # R4 = 7
MUL  R5, R1, R2      # R5 = 60
SUBI R6, R5, 10      # R6 = 50
AND  R7, R1, R2      # R7 = 4
OR   R8, R1, R2      # R8 = 13
XOR  R9, R1, R2      # R9 = 9
SLL  R10, R2, 2      # R10 = 20
SRL  R11, R10, 1     # R11 = 10
ADDI R0, R0, 99      # R0 must stay 0
HALT
""",
        expected_registers={0: 0, 1: 12, 2: 5, 3: 17, 4: 7, 5: 60, 6: 50, 7: 4, 8: 13, 9: 9, 10: 20, 11: 10},
        concepts=["32-bit ALU", "R0 hardwired zero", "EX/MEM forwarding"],
        expected_branch_behaviour="No branches; straight-line execution.",
        suggested_experiments=["Compare forwarding enabled vs disabled to observe RAW stall impact."],
    ),
    Workload(
        id="w02_independent_instructions",
        number=2,
        title="02. Independent Instructions (Ideal Pipeline)",
        category="Pipeline Basics",
        description="Eight completely independent instructions demonstrating ideal 5-stage pipeline throughput (CPI approaching 1.0).",
        source="""# 02. Independent Instructions (Ideal Pipeline)
ADDI R1, R0, 10
ADDI R2, R0, 20
ADDI R3, R0, 30
ADDI R4, R0, 40
ADDI R5, R0, 50
ADDI R6, R0, 60
ADDI R7, R0, 70
ADDI R8, R0, 80
HALT
""",
        expected_registers={1: 10, 2: 20, 3: 30, 4: 40, 5: 50, 6: 60, 7: 70, 8: 80},
        concepts=["Ideal pipelining", "Fill/drain latency", "Zero-stall execution"],
        expected_branch_behaviour="No branches; 9 retired instructions complete in 13 cycles (5 + 9 - 1).",
        suggested_experiments=["Verify 0 stalls and 0 forwarding events with forwarding on or off."],
    ),
    Workload(
        id="w03_consecutive_raw",
        number=3,
        title="03. Consecutive RAW Dependencies",
        category="Data Hazards",
        description="Back-to-back read-after-write dependency chain highlighting EX/MEM and MEM/WB forwarding vs stalls.",
        source="""# 03. Consecutive RAW Dependencies
ADDI R1, R0, 1
ADD  R2, R1, R1      # RAW on R1 (EX/MEM)
ADD  R3, R2, R1      # RAW on R2 (EX/MEM) and R1 (MEM/WB)
ADD  R4, R3, R2      # RAW on R3 and R2
ADD  R5, R4, R3      # RAW on R4 and R3
SUB  R6, R5, R2      # RAW on R5
HALT
""",
        expected_registers={1: 1, 2: 2, 3: 3, 4: 5, 5: 8, 6: 6},
        concepts=["RAW dependencies", "EX/MEM forwarding", "MEM/WB forwarding"],
        expected_branch_behaviour="No branches.",
        suggested_experiments=["Toggle Forwarding OFF and compare total cycles and data stalls."],
    ),
    Workload(
        id="w04_load_use_hazard",
        number=4,
        title="04. Load-Use Hazard",
        category="Data Hazards",
        description="Demonstrates an unavoidable 1-cycle load-use stall even when full EX/MEM and MEM/WB forwarding is enabled.",
        source="""# 04. Load-Use Hazard
ADDI R1, R0, 42
STORE R1, 0(R0)
LOAD  R2, 0(R0)      # Produces R2 at end of MEM
ADD   R3, R2, R1     # Immediate consumer -> 1-cycle load-use stall
ADDI  R4, R3, 8
HALT
""",
        expected_registers={1: 42, 2: 42, 3: 84, 4: 92},
        expected_memory={0: 42},
        concepts=["Load-use hazard", "Mandatory 1-cycle bubble", "MEM/WB forwarding after stall"],
        expected_branch_behaviour="No branches.",
        suggested_experiments=["Inspect timing diagram at LOAD/ADD to observe the 1-cycle STALL followed by MEM/WB forward."],
    ),
    Workload(
        id="w05_store_dependency",
        number=5,
        title="05. Store Operand & Base Dependency",
        category="Data Hazards",
        description="Tests forwarding of both the base address register and the value register into STORE.",
        source="""# 05. Store Operand & Base Dependency
ADDI  R1, R0, 16     # Base address = 16
ADDI  R2, R0, 123    # Value = 123
STORE R2, 0(R1)      # Needs R1 (MEM/WB) and R2 (EX/MEM)
ADDI  R2, R2, 7      # R2 = 130
STORE R2, 4(R1)      # Needs updated R2 forwarded from EX/MEM
LOAD  R3, 0(R1)      # R3 = 123
LOAD  R4, 4(R1)      # R4 = 130
HALT
""",
        expected_registers={1: 16, 2: 130, 3: 123, 4: 130},
        expected_memory={16: 123, 20: 130},
        concepts=["Store data forwarding", "Store base forwarding", "Little-endian memory"],
        expected_branch_behaviour="No branches.",
        suggested_experiments=["Compare with forwarding disabled to confirm architectural equivalence."],
    ),
    Workload(
        id="w06_always_taken_branch",
        number=6,
        title="06. Always-Taken Conditional Branches",
        category="Control Hazards",
        description="Chain of conditional branches that are always taken, favouring Always-Taken and hurting Always-Not-Taken.",
        source="""# 06. Always-Taken Conditional Branches
ADDI R1, R0, 5
ADDI R2, R0, 5
BEQ  R1, R2, step1
ADDI R10, R0, 999    # Never executed
step1:
ADDI R3, R0, 1
BNE  R1, R0, step2
ADDI R10, R0, 888
step2:
ADDI R4, R0, 2
BGE  R1, R2, step3
ADDI R10, R0, 777
step3:
ADD  R5, R3, R4      # R5 = 3
HALT
""",
        expected_registers={1: 5, 2: 5, 3: 1, 4: 2, 5: 3, 10: 0},
        concepts=["Control hazards", "Always-Taken vs Always-Not-Taken", "BTB cold misses"],
        expected_branch_behaviour="3 forward conditional branches, 100% taken.",
        suggested_experiments=["Compare Always Taken with Ideal BTB ON vs OFF to isolate BTB cold-miss penalty."],
    ),
    Workload(
        id="w07_never_taken_branch",
        number=7,
        title="07. Never-Taken Conditional Branches",
        category="Control Hazards",
        description="Conditional branches whose conditions are always false, ideal for Sequential Fetch / Always-Not-Taken.",
        source="""# 07. Never-Taken Conditional Branches
ADDI R1, R0, 10
ADDI R2, R0, 20
BEQ  R1, R2, fail
BGT  R1, R2, fail
BGE  R1, R2, fail
ADDI R3, R1, 5       # R3 = 15
HALT
fail:
ADDI R3, R0, 999
HALT
""",
        expected_registers={1: 10, 2: 20, 3: 15},
        concepts=["Fall-through prediction", "Zero-penalty Not-Taken branches"],
        expected_branch_behaviour="3 conditional branches, 0% taken.",
        suggested_experiments=["Compare Always Not Taken (0 flushes) vs Always Taken (3 flushes) vs Stall."],
    ),
    Workload(
        id="w08_simple_counting_loop",
        number=8,
        title="08. Simple Counting Loop (Sum 1..10)",
        category="Loops",
        description="Classic single backward loop computing sum(1..10) = 55. Demonstrates warm-up and loop-exit mispredictions.",
        source="""# 08. Simple Counting Loop: sum(1..10) = 55
ADDI R1, R0, 10      # Counter = 10
ADDI R2, R0, 0       # Accumulator = 0
loop:
ADD  R2, R2, R1      # R2 += R1
SUBI R1, R1, 1       # R1 -= 1
BGT  R1, R0, loop    # Taken 9 times, Not Taken 1 time
HALT
""",
        expected_registers={1: 0, 2: 55},
        concepts=["Backward loop branch", "BTFNT effectiveness", "1-bit vs 2-bit warmup"],
        expected_branch_behaviour="10 dynamic branch executions: 9 Taken followed by 1 Not Taken (90% taken).",
        suggested_experiments=["Benchmark all 10 strategies and compare direction accuracy vs next-PC accuracy."],
    ),
    Workload(
        id="w09_repeated_loop_with_exit",
        number=9,
        title="09. Repeated Loop with Exit (1-Bit vs 2-Bit)",
        category="Loops",
        description="Outer loop re-entering an inner 4-iteration loop 4 times. Highlights why 2-bit saturating counters outperform 1-bit predictors on repeated loop exits.",
        source="""# 09. Repeated Loop with Exit (1-bit vs 2-bit showcase)
ADDI R1, R0, 4       # Outer count = 4
ADDI R3, R0, 0       # Total iterations = 0
outer:
ADDI R2, R0, 4       # Inner count = 4
inner:
ADDI R3, R3, 1       # R3++
SUBI R2, R2, 1
BGT  R2, R0, inner   # T,T,T,N repeated 4 times
SUBI R1, R1, 1
BGT  R1, R0, outer   # T,T,T,N
HALT
""",
        expected_registers={1: 0, 2: 0, 3: 16},
        concepts=["Two-bit hysteresis", "Double-mispredict in 1-bit predictor", "Nested loop exits"],
        expected_branch_behaviour="Inner branch follows T,T,T,N x 4; 1-bit mispredicts twice per outer iteration, 2-bit mispredicts once.",
        suggested_experiments=["Compare 1-bit vs 2-bit direction accuracy and cycle count."],
    ),
    Workload(
        id="w10_nested_loops",
        number=10,
        title="10. Nested Loops (Matrix Accumulator)",
        category="Loops",
        description="4x5 nested loop accumulating i * j products into memory and a running total.",
        source="""# 10. Nested Loops (4 x 5)
ADDI R1, R0, 0       # i = 0
ADDI R4, R0, 4       # outer limit = 4
ADDI R5, R0, 5       # inner limit = 5
ADDI R6, R0, 0       # total = 0
outer_loop:
ADDI R2, R0, 0       # j = 0
inner_loop:
MUL  R3, R1, R2      # i * j
ADD  R6, R6, R3      # total += i * j
ADDI R2, R2, 1
BLT  R2, R5, inner_loop
ADDI R1, R1, 1
BLT  R1, R4, outer_loop
STORE R6, 0(R0)      # Expected: (0+1+2+3)*(0+1+2+3+4) = 6 * 10 = 60
HALT
""",
        expected_registers={1: 4, 2: 5, 4: 4, 5: 5, 6: 60},
        expected_memory={0: 60},
        concepts=["Nested backward branches", "BTB reuse", "Local vs Global history"],
        expected_branch_behaviour="Inner loop 20 dynamic branches (16T/4N); outer loop 4 dynamic branches (3T/1N).",
        suggested_experiments=["Compare Gshare, Local-History, and Tournament predictors."],
    ),
    Workload(
        id="w11_alternating_branches",
        number=11,
        title="11. Alternating Branch Outcomes (T-N-T-N)",
        category="Dynamic Predictors",
        description="Branch outcome strictly alternates Taken / Not-Taken on every iteration, defeating 1-bit and 2-bit counters while two-level adaptive predictors learn the pattern.",
        source="""# 11. Alternating Branch Outcomes (T, N, T, N, ...)
ADDI R1, R0, 12      # 12 iterations
ADDI R2, R0, 1       # Toggle bit (1, 0, 1, 0, ...)
ADDI R3, R0, 0       # Taken counter
ADDI R4, R0, 0       # Not-taken counter
ADDI R5, R0, 1       # Constant 1
alt_loop:
XOR  R2, R2, R5      # Flip bit: 0, 1, 0, 1, ...
BEQ  R2, R0, is_zero # Alternates T, N, T, N...
ADDI R4, R4, 1
JUMP alt_next
is_zero:
ADDI R3, R3, 1
alt_next:
SUBI R1, R1, 1
BGT  R1, R0, alt_loop
HALT
""",
        expected_registers={1: 0, 2: 1, 3: 6, 4: 6, 5: 1},
        concepts=["Periodic T-N-T-N pattern", "Two-level local/global learning", "1-bit 0% accuracy trap"],
        expected_branch_behaviour="BEQ alternates T,N,T,N 12 times. 1-bit mispredicts nearly every time; Local-History and Gshare converge.",
        suggested_experiments=["Compare 1-bit, 2-bit, Local-History, and Gshare on this workload."],
    ),
    Workload(
        id="w12_correlated_branches",
        number=12,
        title="12. Correlated Branches (Gshare Showcase)",
        category="Dynamic Predictors",
        description="A second branch's outcome is logically correlated with an earlier branch's outcome, demonstrating the strength of Global History (Gshare / Tournament).",
        source="""# 12. Correlated Branches (Gshare Showcase)
ADDI R1, R0, 10      # Iterations
ADDI R2, R0, 0       # Flag toggled each iteration
ADDI R3, R0, 1       # Constant 1
ADDI R4, R0, 0       # Count A
ADDI R5, R0, 0       # Count B
corr_loop:
XOR  R2, R2, R3      # Alternates 1, 0, 1, 0...
BEQ  R2, R0, b1_taken
ADDI R4, R4, 1
b1_taken:
# Branch 2 is directly correlated with Branch 1
BEQ  R2, R0, b2_taken
ADDI R5, R5, 1
b2_taken:
SUBI R1, R1, 1
BGT  R1, R0, corr_loop
HALT
""",
        expected_registers={1: 0, 2: 0, 3: 1, 4: 5, 5: 5},
        concepts=["Branch correlation", "Global History Register (GHR)", "Gshare XOR indexing"],
        expected_branch_behaviour="Branch 2 always matches Branch 1's direction; GHR captures the correlation immediately.",
        suggested_experiments=["Compare 2-bit BHT vs Gshare (GHR width 4) and inspect the GHR trace."],
    ),
    Workload(
        id="w13_forward_branches",
        number=13,
        title="13. Forward Conditional Branches (If/Else)",
        category="Control Hazards",
        description="Series of forward conditional branches modelling typical if-else guard checks.",
        source="""# 13. Forward Conditional Branches
ADDI R1, R0, 15
ADDI R2, R0, 10
ADDI R3, R0, 0
BLT  R1, R2, skip1   # Forward NT (15 < 10 false)
ADDI R3, R3, 1
skip1:
BGT  R1, R2, skip2   # Forward T (15 > 10 true)
ADDI R3, R3, 100
skip2:
BLE  R1, R2, skip3   # Forward NT
ADDI R3, R3, 2
skip3:
BGE  R1, R2, skip4   # Forward T
ADDI R3, R3, 200
skip4:
HALT
""",
        expected_registers={1: 15, 2: 10, 3: 3},
        concepts=["Forward branches", "BTFNT forward heuristic", "Signed comparisons"],
        expected_branch_behaviour="4 forward branches: 2 Taken, 2 Not Taken.",
        suggested_experiments=["Inspect BTFNT vs Always Taken vs Always Not Taken."],
    ),
    Workload(
        id="w14_backward_branches",
        number=14,
        title="14. Backward Conditional Branches (Multi-Loop)",
        category="Control Hazards",
        description="Two consecutive backward loops testing BTFNT backward-taken prediction and BTB hits.",
        source="""# 14. Backward Conditional Branches
ADDI R1, R0, 6
ADDI R2, R0, 0
loop_a:
ADDI R2, R2, 2
SUBI R1, R1, 1
BNE  R1, R0, loop_a  # Backward: 5T, 1N -> R2 = 12
ADDI R3, R0, 6
loop_b:
ADDI R2, R2, 3
SUBI R3, R3, 1
BNE  R3, R0, loop_b  # Backward: 5T, 1N -> R2 = 30
HALT
""",
        expected_registers={1: 0, 2: 30, 3: 0},
        concepts=["Backward branches", "BTFNT heuristic", "BTB target caching"],
        expected_branch_behaviour="12 backward branches: 10 Taken, 2 Not Taken (83.3% taken).",
        suggested_experiments=["Compare BTFNT vs Always Not Taken and observe speedup."],
    ),
    Workload(
        id="w15_bht_aliasing",
        number=15,
        title="15. Branch Predictor Aliasing Stress",
        category="Predictor Architecture",
        description="Places opposing-behavior branches at addresses separated by 16 bytes (4 instructions) so they collide in small BHTs (e.g., BHT size 4).",
        source="""# 15. Branch Predictor Aliasing (Set BHT size = 4 to maximize aliasing)
ADDI R1, R0, 6       # Loop iterations
ADDI R2, R0, 1       # Always nonzero
ADDI R3, R0, 0       # Counter
alias_loop:
# Branch A at addr 0x0C (index 3 mod 4): Always NOT taken
BEQ  R2, R0, target_a
NOP
NOP
NOP
# Branch B at addr 0x1C (index 3 mod 4): Always TAKEN -> collides with Branch A!
BNE  R2, R0, target_b
target_a:
ADDI R3, R3, 99
target_b:
ADDI R3, R3, 1
SUBI R1, R1, 1
BGT  R1, R0, alias_loop
HALT
""",
        expected_registers={1: 0, 2: 1, 3: 6},
        concepts=["BHT destructive aliasing", "Table size sensitivity", "Collision counters"],
        expected_branch_behaviour="Branch A (NT) and Branch B (T) map to the same BHT index when BHT size = 4.",
        suggested_experiments=["Run with BHT size = 4 vs BHT size = 16 and inspect BHT aliasing events."],
    ),
    Workload(
        id="w16_btb_capacity_stress",
        number=16,
        title="16. BTB Capacity & Eviction Stress",
        category="Predictor Architecture",
        description="Loops across 6 distinct taken branches so a 4-entry BTB suffers continuous LRU/FIFO evictions while an 8-entry BTB achieves high hit rates.",
        source="""# 16. BTB Capacity Stress (6 distinct taken branches in a loop)
ADDI R1, R0, 4       # 4 outer passes
ADDI R2, R0, 1
ADDI R3, R0, 0
btb_loop:
BNE  R2, R0, b1
NOP
b1:
BNE  R2, R0, b2
NOP
b2:
BNE  R2, R0, b3
NOP
b3:
BNE  R2, R0, b4
NOP
b4:
BNE  R2, R0, b5
NOP
b5:
ADDI R3, R3, 1
SUBI R1, R1, 1
BGT  R1, R0, btb_loop
HALT
""",
        expected_registers={1: 0, 2: 1, 3: 4},
        concepts=["BTB capacity misses", "LRU vs FIFO eviction", "Direction accuracy vs Next-PC accuracy"],
        expected_branch_behaviour="6 distinct taken branches exceed a 4-entry BTB capacity, causing thrashing.",
        suggested_experiments=["Compare BTB size 4 vs BTB size 8 vs Ideal BTB."],
    ),
    Workload(
        id="w17_structural_memory_conflict",
        number=17,
        title="17. Structural Memory Conflict",
        category="Structural Hazards",
        description="Dense sequence of LOAD and STORE instructions that trigger structural stalls when Unified Single-Port Memory is enabled.",
        source="""# 17. Structural Memory Conflict (Enable Unified Memory to see stalls)
ADDI  R1, R0, 10
ADDI  R2, R0, 20
ADDI  R3, R0, 30
ADDI  R4, R0, 40
STORE R1, 0(R0)
STORE R2, 4(R0)
STORE R3, 8(R0)
STORE R4, 12(R0)
LOAD  R5, 0(R0)
LOAD  R6, 4(R0)
LOAD  R7, 8(R0)
LOAD  R8, 12(R0)
ADD   R9, R5, R6
ADD   R10, R7, R8
ADD   R11, R9, R10   # R11 = 100
HALT
""",
        expected_registers={1: 10, 2: 20, 3: 30, 4: 40, 5: 10, 6: 20, 7: 30, 8: 40, 9: 30, 10: 70, 11: 100},
        expected_memory={0: 10, 4: 20, 8: 30, 12: 40},
        concepts=["Harvard vs Unified memory", "Structural stall cycles", "IF vs MEM port arbitration"],
        expected_branch_behaviour="No branches; 8 memory operations cause structural stalls under Unified Memory.",
        suggested_experiments=["Switch Memory Architecture between Harvard and Unified and compare structural stalls."],
    ),
    Workload(
        id="w18_mixed_arith_memory",
        number=18,
        title="18. Mixed Arithmetic, Memory & Array Sum",
        category="Realistic Kernels",
        description="Populates a 6-element integer array in data memory and sums it in a second loop.",
        source="""# 18. Array Populate & Sum (10, 20, 30, 40, 50, 60 -> sum = 210)
ADDI  R1, R0, 0      # ptr = 0
ADDI  R2, R0, 6      # count = 6
ADDI  R3, R0, 10     # val = 10
fill_loop:
STORE R3, 0(R1)
ADDI  R3, R3, 10
ADDI  R1, R1, 4
SUBI  R2, R2, 1
BGT   R2, R0, fill_loop

ADDI  R1, R0, 0      # ptr = 0
ADDI  R2, R0, 6      # count = 6
ADDI  R4, R0, 0      # sum = 0
sum_loop:
LOAD  R5, 0(R1)
ADD   R4, R4, R5     # Load-use hazard here
ADDI  R1, R1, 4
SUBI  R2, R2, 1
BGT   R2, R0, sum_loop
STORE R4, 32(R0)     # Store final sum (210) at 0x20
HALT
""",
        expected_registers={1: 24, 2: 0, 3: 70, 4: 210, 5: 60},
        expected_memory={0: 10, 4: 20, 8: 30, 12: 40, 16: 50, 20: 60, 32: 210},
        concepts=["Combined data/control/structural hazards", "Array traversal", "Load-use inside loop"],
        expected_branch_behaviour="Two loops of 6 iterations each (10 Taken, 2 Not Taken).",
        suggested_experiments=["Run full benchmark across all strategies with both Harvard and Unified memory."],
    ),
    Workload(
        id="w19_seeded_prng_branches",
        number=19,
        title="19. Seeded Pseudo-Random Branch Workload",
        category="Dynamic Predictors",
        description="Deterministic LCG pseudo-random generator (seed=1337) driving hard-to-predict data-dependent branches.",
        source="""# 19. Seeded Pseudo-Random Branch Workload (LCG seed = 1337)
ADDI R1, R0, 1337    # Seed
ADDI R2, R0, 17      # Multiplier
ADDI R3, R0, 43      # Increment
ADDI R4, R0, 16      # Iterations
ADDI R5, R0, 1       # Bit mask
ADDI R6, R0, 0       # Odd count
ADDI R7, R0, 0       # Even count
prng_loop:
MUL  R1, R1, R2
ADD  R1, R1, R3
AND  R8, R1, R5      # R8 = R1 & 1
BEQ  R8, R0, is_even
ADDI R6, R6, 1
JUMP prng_next
is_even:
ADDI R7, R7, 1
prng_next:
SUBI R4, R4, 1
BGT  R4, R0, prng_loop
HALT
""",
        expected_registers={2: 17, 3: 43, 4: 0, 5: 1, 6: 8, 7: 8},
        concepts=["Data-dependent unpredictability", "Limits of branch prediction", "Deterministic seeding"],
        expected_branch_behaviour="LCG parity bit alternates/varies deterministically; illustrates predictor accuracy ceiling.",
        suggested_experiments=["Compare Tournament, Gshare, 2-bit, and Static predictors on unpredictable branches."],
        seed=1337,
    ),
    Workload(
        id="w20_wrong_path_reg_protection",
        number=20,
        title="20. Wrong-Path Register Write Protection",
        category="Speculation Safety",
        description="Verifies that speculative wrong-path instructions fetched after a mispredicted branch never corrupt architectural registers.",
        source="""# 20. Wrong-Path Register Write Protection
ADDI R1, R0, 1
ADDI R2, R0, 1
ADDI R10, R0, 77     # Protected sentinel value
BEQ  R1, R2, safe_target
ADDI R10, R0, 999    # Wrong-path write (must be squashed!)
ADDI R11, R0, 888    # Wrong-path write (must be squashed!)
ADDI R12, R0, 777    # Wrong-path write (must be squashed!)
safe_target:
ADDI R13, R10, 1     # Must equal 78
HALT
""",
        expected_registers={1: 1, 2: 1, 10: 77, 11: 0, 12: 0, 13: 78},
        concepts=["Speculative squashing", "Architectural register integrity", "EX/MEM branch flush"],
        expected_branch_behaviour="Taken branch; under Always-Not-Taken, 2-3 wrong-path ADDI instructions enter the pipeline and must be flushed.",
        suggested_experiments=["Test with Always Not Taken and MEM-stage branch resolution; verify R10=77, R11=0, R12=0."],
    ),
    Workload(
        id="w21_wrong_path_mem_protection",
        number=21,
        title="21. Wrong-Path Memory Write Protection",
        category="Speculation Safety",
        description="Verifies that speculative wrong-path STORE instructions are flushed before reaching MEM and never overwrite data memory.",
        source="""# 21. Wrong-Path Memory Write Protection
ADDI  R1, R0, 55
STORE R1, 0(R0)      # Architectural MEM[0] = 55
ADDI  R2, R0, 999
BEQ   R1, R1, mem_safe
STORE R2, 0(R0)      # Wrong-path STORE (must NOT corrupt MEM[0]!)
STORE R2, 4(R0)      # Wrong-path STORE (must NOT write MEM[4]!)
mem_safe:
LOAD  R3, 0(R0)      # Must read 55
HALT
""",
        expected_registers={1: 55, 2: 999, 3: 55},
        expected_memory={0: 55},
        concepts=["Speculative memory safety", "In-order MEM write ordering", "Flush recovery"],
        expected_branch_behaviour="Taken branch; wrong-path STOREs enter IF/ID/EX under Not-Taken prediction and are flushed.",
        suggested_experiments=["Run under Always Not Taken with ID, EX, and MEM resolution and verify MEM[0]==55."],
    ),
    Workload(
        id="w22_wrong_path_halt_protection",
        number=22,
        title="22. Wrong-Path HALT Protection",
        category="Speculation Safety",
        description="Places HALT immediately on the wrong path of a taken branch to verify that a speculative HALT cannot prematurely terminate execution.",
        source="""# 22. Wrong-Path HALT Protection
ADDI R1, R0, 10
ADDI R2, R0, 10
BEQ  R1, R2, continue_exec
HALT                 # Speculative wrong-path HALT (must be flushed!)
HALT
continue_exec:
ADDI R3, R1, 25      # Must execute and produce R3 = 35
ADDI R4, R3, 5       # Must execute and produce R4 = 40
HALT                 # Real architectural HALT
""",
        expected_registers={1: 10, 2: 10, 3: 35, 4: 40},
        concepts=["Speculative HALT safety", "Fetch-halted rollback on flush", "WB-only retirement"],
        expected_branch_behaviour="Under Always-Not-Taken, wrong-path HALT is fetched, suspends fetch, is flushed on branch resolution, and execution resumes at continue_exec.",
        suggested_experiments=["Run with Always Not Taken + MEM resolution and verify R3=35 and R4=40."],
    ),
]

_WORKLOAD_MAP: Dict[str, Workload] = {w.id: w for w in WORKLOADS}


def list_workloads() -> List[Dict[str, Any]]:
    return [w.to_dict() for w in WORKLOADS]


def get_workload(workload_id: str) -> Optional[Workload]:
    return _WORKLOAD_MAP.get(workload_id)
