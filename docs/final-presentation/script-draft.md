# Presentation script: first draft

Chess in the Hand of AI · IT3160E Introduction to AI · HUST

## Rules for everyone

- **No paper and no phone during the talk.** Learn your own part. You do not need to say these exact words: know the idea, then say it in your own simple English.
- Speak **slowly and clearly**. Look at the audience, not at the screen.
- Point at the picture or the number on your slide while you talk about it.
- Each person is scored on their own part, so **know your slide well** and be ready for the question under it.
- Plan: about **10 minutes of slides**, then the **4-minute demo video**, about 1 minute spare. (Ask the lecturer for the exact time.) That is about **45 seconds per slide**.
- **[NOT DONE YET]** marks parts that wait for an experiment or a file. Do not invent numbers for them.

## Slide plan

| # | Slide | Presenter |
|---|---|---|
| 1 | Title | Hưng |
| 2 | Problem, input and output | Hưng |
| 3 | Model and formulation | Tuấn |
| 4 | Architecture | Hưng |
| 5 | Level 1: greedy | Jacques |
| 6 | Level 2: minimax | Tuấn |
| 7 | Level 3: alpha-beta | Harry |
| 8 | Level 4 and the heuristic | Hưng |
| 9 | User interface | Yanis |
| 10 | Data | Jacques |
| 11 | Results against the baselines | Hưng (Exp 4), Harry (Exp 5), Tuấn (Exp 3), Hưng (Exp 6) |
| 12 | Demo | Hưng |
| 13 | Conclusion and limits | Hưng |

---

## 1. Title (Hưng)

"Good morning. We are the team of **Chess in the Hand of AI**. We built a chess game where you can play against four AI levels, from Easy to Master. Each level adds one known search technique. I am Hưng, the team leader. With me are Tuấn, Harry, Jacques and Yanis. Each of us will present our own part."

## 2. Problem, input and output (Hưng)

"Chess is a two-player, zero-sum game with perfect information. Zero-sum means one player's win is the other player's loss. Perfect information means both players see the whole board.
The problem: there are too many positions to check them all. In our test positions a player has about **28 legal moves** on average, so looking only 4 half-moves ahead already means about **500,000 positions** for plain minimax.
The **input** is a board position and a limit: time, depth, or number of positions. The **output** is one legal move. We use only classical search. There is no machine learning."

Likely question: *Why not search to the end of the game?* Answer: the tree grows like b to the power d; it is far too big.

## 3. Model and formulation (Tuấn)

"We model chess as a **game tree**. Each node is a position and each edge is a move. As in the course slides, a game has six parts: the initial state, the player to move, the legal actions, the result of a move, the terminal test, and the utility: win, loss or draw.
We cannot reach the end of the game, so we stop at a depth limit. There we use an **evaluation function**: a quick estimate of how good the position is. It plays the same role as h(n) in A star."

Likely question: *What is the utility for a draw?* Answer: zero.

## 4. Architecture (Hưng)

"Here is our system. The user interface talks to the game logic, which checks the rules, undo and draw rules. The game asks an engine for a move through **one shared function**: search, with the board and the limits. It returns the move and some statistics, like depth and positions searched.
All four levels follow this same interface. So we can swap levels in the app, and our experiment scripts use exactly the same code as the app."

Likely question: *Why one interface?* Answer: every level can be tested in the same way and changed without touching the rest.

## 5. Level 1: greedy (Jacques)

"Level 1 is **greedy**. It tries every legal move, looks only one half-move ahead, and keeps the move with the best **material** score. Piece values are pawn 100, knight 320, bishop 330, rook 500, queen 900. If two moves have the same score, it picks one at random, with a fixed seed in the experiments.
Its weakness: it never looks at the opponent's reply. For example, it takes a pawn with its queen and loses the queen on the next move."

Likely question: *Why is the king worth 0?* Answer: the king can never be captured, so it is not counted as material.

## 6. Level 2: minimax (Tuấn)

"Level 2 uses **minimax** at depth 3. MAX chooses the move with the highest value, MIN the move with the lowest. To score positions it uses the **Simplified evaluation**: material plus a table for each piece, so for example a knight in the centre is worth more than a knight in the corner.
The problem is the cost. Minimax looks at every branch: at depth 4 it searches about **505,000 positions** for one move."

Likely question: *Why depth 3?* Answer: depth 4 already takes about a minute per move in Python.

## 7. Level 3: alpha-beta (Harry)

"Level 3 uses **alpha-beta pruning**. It skips branches that cannot change the final choice, so it gives **the same result as minimax**: we checked this on 50 positions, the score was always the same.
Two more ideas: **move ordering** tries the best moves first, like capturing a big piece with a small one. **Iterative deepening** searches depth 1, then 2, then 3, until the budget is used.
At depth 4: minimax 505,000 positions, alpha-beta 18,000, with ordering only **5,400**. That is **87 times faster** than minimax."

Likely question: *Why is the result the same as minimax?* Answer: a branch is cut only when it cannot be chosen anyway.

## 8. Level 4 and the heuristic (Hưng)

"Level 4 adds two things. First, **quiescence search**. At the depth limit, it keeps looking at captures until the position is quiet. This fixes the **horizon effect**: without it, the engine can take a pawn and not see that it loses its queen right after.
Second, a better evaluation: **PeSTO**. It has two sets of tables, one for the middlegame and one for the endgame, and mixes them by the game phase: score equals middlegame times phase plus endgame times 24 minus phase, divided by 24. The tables were made by Ronald Friederich; we only copy the numbers, we train nothing."

Likely question: *What is the game phase?* Answer: it counts the pieces left; 24 at the start, 0 when only kings and pawns remain.

## 9. User interface (Yanis)

"This is our app, made with Pygame. You choose who plays White and Black: a human or Level 1 to 4, and the thinking time per move. The **evaluation bar** on the left shows who is better. The panel shows the AI's move, the depth, the number of positions searched and the score. You also see the captured pieces and the move list. With the fen option, the app can start from any position, which we use in the demo."

Likely question: *How does the bar know who is better?* Answer: it shows the score of the last AI search.

## 10. Data (Jacques)

"We train nothing, so there is no training data. Our test data:
**25 well-known openings**, checked and named with the Lichess opening database, which is open data. **50 WAC puzzles**, a classic open set of tactical puzzles. **50 test positions** for counting nodes. And **simulated data**: 500 games between our engines.
Each opening is played twice, once with each colour, so no side gets the better position."

Likely question: *Why openings?* Answer: our engines always play the same move, so without openings every game would be the same.

## 11. Results against the baselines

**Experiment 4, levels (Hưng):** "Every level beat every lower level, and the random player lost all its games. The close pairs: Level 3 scored **85%** against Level 2, and Level 4 scored **97%** against Level 3. Against all other engines, the Elo is Level 1 minus 191, Level 2 plus 26, Level 3 plus 164 and Level 4 plus 849."

**Experiment 5, puzzles (Harry):** "Out of 50 puzzles: Level 1 solved **20%**, Level 2 **54%**, Level 3 **58%**, Level 4 **80%**. The big jump is Level 4."

**Experiment 3, evaluation (Tuấn):** "We kept Level 3's search and changed only the evaluation. Piece-square tables clearly help: Simplified beat material-only **66%** of the time, and PeSTO beat material **69%**. PeSTO against Simplified was **59%**, but with 50 games that difference is not certain."

**Experiment 6, parts of Level 4 (Hưng):** "Which part of Level 4 helps? Against Level 3, adding only **quiescence search** scored **91%**; adding only **PeSTO** scored **59%**; Level 4 with both scored **97%**. In the puzzles: Level 3 58%, + PeSTO 64%, + quiescence **76%**, Level 4 80%. So most of Level 4's strength comes from quiescence search."

Likely question: *Why no Elo for some pairs?* Answer: when one side wins every game, the Elo gap is infinite, so we show the score instead.

Likely question: *Why does quiescence help so much?* Answer: without it, the search stops in the middle of an exchange and misjudges the position (the horizon effect).

## 12. Demo (Hưng)

"Now our 4-minute demo video. Watch for three things: Level 1 falls into a trap that Level 4 avoids; Level 4 finds a queen sacrifice that Level 3 misses; and a game between Level 4 and Level 3." **[NOT DONE YET: the video]**

## 13. Conclusion and limits (Hưng)

"To conclude: each level is stronger than the one below, and each step comes from one known technique. Alpha-beta with move ordering made the search **87 times faster** with the same result. Quiescence search gave the biggest jump in strength: alone it scored 91% against Level 3.
Our limits: Python is slow, so the search reaches only about depth 4. We have no transposition table, and the evaluation does not look at pawn structure or king safety. These are our next steps. Thank you. We are happy to answer your questions."

---

Sources of the numbers: Experiments 1–2 (`results/exp12_nodes.csv`), 3 (`results/exp3_evaluation.csv`), 4 (`results/exp4_levels.csv`), 5 (`results/exp5_puzzles.csv`) and 6 (`results/exp6_level4_parts.csv`, `results/exp6_level4_puzzles.csv`), all run on Hưng's laptop: Intel Core i5-11400H (6 cores, 12 threads), 16 GB RAM, Windows 11, Python 3.13.1, python-chess 1.11.2. Search depths are medians over games (see `results/exp4_run_info.txt`).
