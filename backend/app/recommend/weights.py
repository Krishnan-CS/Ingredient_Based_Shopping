"""Score weights. Integers keep each reason's contribution easy to state; the ranking tests fix the relative order.

A product's score is the sum of:
- PREFER for each Prefer term in its composition;
- LIMIT (negative) for each Limit term in its composition;
- GOAL times the goal state (+1 good, -1 poor, 0 neither) for each of the profile's nutrition goals.
Unknown goal states count 0.
"""

PREFER = 3
LIMIT = -3
GOAL = 2
MAX_ALTERNATIVES = 5
