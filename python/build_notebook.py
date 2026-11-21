"""Turn lgd_cells.py (# %% cell markers) into a Colab-ready .ipynb."""
import json, pathlib, re

src = pathlib.Path(__file__).with_name("lgd_cells.py").read_text()
cells = []
for block in re.split(r"^# %%", src, flags=re.M)[1:]:
    md = block.startswith(" [markdown]")
    body = block.split("\n", 1)[1].strip("\n")
    if md:
        text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines())
        cells.append({"cell_type": "markdown", "metadata": {}, "source": text})
    else:
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": body})
nb = {
    "nbformat": 4, "nbformat_minor": 5,
    "metadata": {"colab": {"provenance": [], "name": "SEM_learned_decomposition.ipynb"},
                 "kernelspec": {"name": "python3", "display_name": "Python 3"},
                 "accelerator": "GPU"},
    "cells": cells,
}
out = pathlib.Path(__file__).with_name("SEM_learned_decomposition.ipynb")
out.write_text(json.dumps(nb, indent=1))
print(f"wrote {out.name} with {len(cells)} cells")
