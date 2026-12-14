"""Makes figures/teaser.pdf (first page): the app screenshot figures/ui.png with numbered markers.

Run from the repository root: python docs/report/figures/make_teaser.py
Needs matplotlib. The numbers are explained in the caption of Figure 1 (report.tex).
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt

SRC = "docs/report/figures/ui.png"
OUT = "docs/report/figures/teaser.pdf"
HUST_RED = "#BE1E2D"

# Marker centres in screenshot pixels (x from the left, y from the top). The screenshot is
# 1072 x 720: board squares are 80 px from (56, 40), the panel text starts at x = 732.
MARKERS = [
    (1, 25, 350),    # evaluation bar (the boundary is the score)
    (2, 446, 214),   # last move exd5 (e6 -> d5)
    (3, 528, 450),   # selected knight on f3, legal moves shown as dots
    (4, 713, 126),   # who plays each side, and the AI time
    (5, 713, 261),   # buttons: new game, undo, flip, theme, sound
    (6, 713, 378),   # search information of the last engine move
    (7, 713, 452),   # captured pieces
    (8, 713, 510),   # move list
]

img = mpimg.imread(SRC)
h, w = img.shape[:2]
fig = plt.figure(figsize=(7.0, 7.0 * h / w))
ax = fig.add_axes([0, 0, 1, 1])
ax.imshow(img, extent=(0, w, h, 0), interpolation="lanczos")
ax.set_xlim(0, w)
ax.set_ylim(h, 0)
ax.axis("off")

for number, x, y in MARKERS:
    ax.add_patch(plt.Circle((x, y), 15, facecolor=HUST_RED, edgecolor="white", linewidth=2.2,
                            zorder=3, path_effects=[pe.SimplePatchShadow(offset=(1.2, -1.2),
                                                                         alpha=0.35), pe.Normal()]))
    ax.text(x, y + 0.5, str(number), color="white", fontsize=10.5, fontweight="bold",
            ha="center", va="center", zorder=4)

# Thin frame around the screenshot.
ax.add_patch(plt.Rectangle((0.5, 0.5), w - 1, h - 1, fill=False, edgecolor="#9a9a9a",
                           linewidth=0.8, zorder=5))
fig.savefig(OUT)
print("wrote", OUT)
