"""Analysis layer for the GAN co-evolution experiment (see gan-eval-plan).

Reads the per-generation memory snapshots written by ``game.gan.run_gan``
(``runs/.../<run>/genNN/memory_{attacker,detector}.md``) and turns
them into the learning-dynamics metrics that answer the research questions:
who learns faster, do the agents converge, and does knowing the opponent adapts
(the ``informed``/``blind`` A/B condition) change behavior.

This module (memory_trace) needs NO embedding model — it works on confidence
markers, cross-generation lesson matching (difflib), and the rule-ID vocabulary.
The embedding-based convergence (cosine similarity, coverage heatmap) is a later
chunk.
"""
