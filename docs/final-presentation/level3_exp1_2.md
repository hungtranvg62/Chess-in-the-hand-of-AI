# Slide content: Level 3 and Experiments 1-2 (Harry)

## Slide: Level 3 (Hard): alpha-beta + move ordering + iterative deepening

- **Alpha-beta:** same result as minimax, but skips branches the opponent would never allow (cut-off when score >= beta). Negamax form: one function, score from the side to move.
- **Move ordering:** best move from the last iteration, then captures by MVV-LVA (pawn takes queen first), then promotions, then quiet moves. Good moves first = more cut-offs.
- **Iterative deepening:** depth 1, 2, 3... until the node budget (26,000 nodes, about 2 s). Always has a move; the previous best move is searched first.
- **Evaluation:** Simplified (material + piece-square tables).
- **Result (Exp 2, depth 4):** about 505,000 -> 5,400 nodes (geometric mean, x93 fewer), 59 s -> 0.7 s per position (mean time, 87x faster). Depth reached with 26,000 nodes: 3 (minimax) -> 4 (Level 3, median; mean 4.24).
- **Times measured on Hưng's laptop:** Intel Core i5-11400H (6 cores, 12 threads), 16 GB RAM, Windows 11, Python 3.13.1, python-chess 1.11.2, 6 searches in parallel (`results/nodes_run_info.txt`).

Visual: results/analysis/exp12_nodes/nodes_vs_depth.png

## Experiment 1 (correctness), 3 lines

- Alpha-beta gives exactly the minimax score in 100% of cases: 50 positions x depth 1-4, with and without move ordering, with a transposition table.
- The move differs only once (depth 1, two moves with the same score), which is allowed.
- So the pruning is correct: it saves work without changing the result.

## Experiment 2 (search efficiency), 3 lines

- At depth 4, alpha-beta searches 3.6% of the minimax nodes, and 1.1% with move ordering (geometric mean, 50 positions).
- b* drops from 27.2 (minimax) to 11.9 (alpha-beta) and 8.5 (with ordering); the saving grows with depth.
- The transposition table adds only 7% at fixed depth 4 with a fresh table; with the same node budget, Level 3 searches about one depth deeper than minimax.
