"""Trial sequences and event codes for the ERP CORE tasks.

Everything here is plain numpy/pandas, with no PsychoPy dependency, so the
designs can be built, inspected and tested without a display.

Each ``*_design`` function returns one row per trial of the main task, and
each ``*_practice`` function one row per practice trial. The randomisation
follows the ERP CORE Presentation scripts (version 11.20.18), and the event
codes are the ones in the published ERP CORE data, so that the same binning
rules apply to recordings made here and to the published recordings.

Columns shared by all designs:

``block``           block number, starting at 1 (0 for practice)
``trial``           trial number within the block, starting at 1
``event_code``      code sent at stimulus onset
``correct_button``  1 or 2: the response button that is correct (absent for
                    the MMN, which needs no response)
``isi``             seconds from the offset of this stimulus to the onset of
                    the next one
"""

import numpy as np
import pandas as pd

from . import stimuli

RESPONSE_CORRECT = 201
RESPONSE_INCORRECT = 202


def _rng(seed):
    if isinstance(seed, np.random.Generator):
        return seed
    return np.random.default_rng(seed)


def _isis(rng, isi_range, n):
    """Intervals in seconds, uniform over whole milliseconds (both ends included)."""
    low, high = (int(round(1000 * t)) for t in isi_range)
    return rng.integers(low, high + 1, n) / 1000.0


def _other(button):
    return 2 if button == 1 else 1


# P3: active visual oddball
# -------------------------

P3_LETTERS = ["A", "B", "C", "D", "E"]


def p3_event_code(target, stimulus):
    """Target number then stimulus number (both 1-5): 11, 22, ... are targets."""
    return 10 * target + stimulus


def _p3_block(rng, target, n_targets, n_nontargets, response_mapping, isi_range):
    nontargets = [i for i in range(1, len(P3_LETTERS) + 1) if i != target]
    order = [target] * n_targets
    # Each non-target letter is shown equally often: whole shuffled sets are
    # added until there are enough, and the surplus is dropped.
    while len(order) < n_targets + n_nontargets:
        order.extend(rng.permutation(nontargets).tolist())
    order = rng.permutation(order[: n_targets + n_nontargets])
    is_target = order == target
    return pd.DataFrame(
        dict(
            trial=np.arange(1, len(order) + 1),
            target_letter=P3_LETTERS[target - 1],
            letter=[P3_LETTERS[i - 1] for i in order],
            stim_type=np.where(is_target, "target", "nontarget"),
            event_code=[p3_event_code(target, i) for i in order],
            correct_button=np.where(is_target, response_mapping, _other(response_mapping)),
            isi=_isis(rng, isi_range, len(order)),
        )
    )


def p3_design(seed=None, block_order=None, n_targets=8, n_nontargets=32,
              response_mapping=1, isi_range=(1.2, 1.4)):
    """Five blocks of 40 letters; each letter is the target in one block.

    block_order: target letter number (1-5) for each block. By default every
        letter is the target once, in random order.
    response_mapping: the button (1 or 2) that is correct for targets.
    """
    rng = _rng(seed)
    if block_order is None:
        block_order = rng.permutation(np.arange(1, len(P3_LETTERS) + 1)).tolist()
    blocks = []
    for number, target in enumerate(block_order, start=1):
        block = _p3_block(rng, target, n_targets, n_nontargets, response_mapping, isi_range)
        block.insert(0, "block", number)
        blocks.append(block)
    return pd.concat(blocks, ignore_index=True)


def p3_practice(seed=None, target=1, n_trials=10, n_targets=8, n_nontargets=32,
                response_mapping=1, isi_range=(1.2, 1.4)):
    """Practice block. The original gives targets:non-targets as 8:32 of the
    trials rounded down, which is 2 targets in 10 trials."""
    rng = _rng(seed)
    practice_targets = int(n_targets / n_nontargets * n_trials)
    block = _p3_block(rng, target, practice_targets, n_trials - practice_targets,
                      response_mapping, isi_range)
    block.insert(0, "block", 0)
    return block


# N170: face perception
# ---------------------

N170_CONDITIONS = ["face", "car", "scrambled_face", "scrambled_car"]


_N170_CODE_OFFSET = {"face": 0, "car": 40, "scrambled_face": 100, "scrambled_car": 140}


def n170_stimuli():
    """The image table: event code, condition, category, practice flag, file path.

    Faces have codes 1-40, cars 41-80, scrambled faces 101-140 and scrambled
    cars 141-180. Practice images have code 0.
    """
    rows = []
    for condition, files in stimuli.n170_images().items():
        for i, path in enumerate(files):
            practice = i >= 40
            rows.append(dict(
                event_code=0 if practice else _N170_CODE_OFFSET[condition] + i + 1,
                condition=condition,
                category="texture" if condition.startswith("scrambled") else "object",
                practice=practice,
                file=str(path),
            ))
    return pd.DataFrame(rows)


def _n170_rows(rows, rng, response_mapping, isi_range):
    trials = pd.DataFrame(rows).reset_index(drop=True)
    is_object = trials["category"] == "object"
    trials.insert(0, "trial", np.arange(1, len(trials) + 1))
    trials["correct_button"] = np.where(is_object, response_mapping, _other(response_mapping))
    trials["isi"] = _isis(rng, isi_range, len(trials))
    return trials[["trial", "condition", "category", "event_code", "file", "correct_button", "isi"]]


def n170_design(seed=None, trials_per_condition=80, response_mapping=1, isi_range=(1.1, 1.3)):
    """320 trials, 80 of each of faces, cars, scrambled faces and scrambled cars.

    The four conditions are mixed at random. Within a condition, all 40 images
    are shown once, in random order, before any is repeated.

    response_mapping: the button (1 or 2) that is correct for objects.
    """
    rng = _rng(seed)
    table = n170_stimuli()
    table = table[~table["practice"]]
    queues = {}
    for condition in N170_CONDITIONS:
        images = table[table["condition"] == condition]
        order = []
        while len(order) < trials_per_condition:
            order.extend(rng.permutation(len(images)).tolist())
        queues[condition] = images.iloc[order[:trials_per_condition]].to_dict("records")
    sequence = rng.permutation(np.repeat(N170_CONDITIONS, trials_per_condition))
    rows = [queues[condition].pop(0) for condition in sequence]
    trials = _n170_rows(rows, rng, response_mapping, isi_range)
    trials.insert(0, "block", 1)
    return trials


def n170_practice(seed=None, n_trials=10, response_mapping=1, isi_range=(1.1, 1.3)):
    """Practice trials with the six object and six texture practice images.

    As in the original, the images are taken in a fixed order (objects first)
    up to the number of trials and then shuffled, so ten trials are six objects
    and four textures.
    """
    rng = _rng(seed)
    table = n170_stimuli()
    table = table[table["practice"]]
    pool = pd.concat([table[table["category"] == "object"],
                      table[table["category"] == "texture"]])
    repeats = int(np.ceil(n_trials / len(pool)))
    pool = pd.concat([pool] * repeats).iloc[:n_trials]
    rows = pool.iloc[rng.permutation(len(pool))].to_dict("records")
    trials = _n170_rows(rows, rng, response_mapping, isi_range)
    trials.insert(0, "block", 0)
    return trials


# MMN: passive auditory oddball
# -----------------------------

MMN_STANDARD = 80
MMN_DEVIANT = 70
MMN_INITIAL_STANDARD = 180


def mmn_design(seed=None, n_stimuli=1000, p_standard=0.8, n_initial_standards=15,
               min_standards_between_deviants=1, isi_range=(0.45, 0.55)):
    """1000 tones: 800 standards and 200 deviants, in random order.

    The sequence starts with a run of standards (code 180), and every deviant
    is preceded by at least one standard.
    """
    rng = _rng(seed)
    n_standards = int(np.ceil(p_standard * n_stimuli))
    n_deviants = n_stimuli - n_standards
    # Standards that are free to go anywhere, after setting aside the initial
    # run and the ones that are tied to a deviant.
    n_free = n_standards - n_initial_standards - n_deviants * min_standards_between_deviants
    if n_free < 0:
        raise ValueError("Not enough standards to build the sequence with these settings.")
    slots = rng.permutation(np.repeat(["standard", "deviant"], [n_free, n_deviants]))
    sequence = ["standard"] * n_initial_standards
    for slot in slots:
        if slot == "deviant":
            sequence.extend(["standard"] * min_standards_between_deviants)
        sequence.append(slot)
    codes = [MMN_STANDARD if s == "standard" else MMN_DEVIANT for s in sequence]
    codes[:n_initial_standards] = [MMN_INITIAL_STANDARD] * n_initial_standards
    return pd.DataFrame(
        dict(
            block=1,
            trial=np.arange(1, len(sequence) + 1),
            stim_type=sequence,
            event_code=codes,
            isi=_isis(rng, isi_range, len(sequence)),
        )
    )


# N2pc: simple visual search
# --------------------------

N2PC_COLORS = {"blue": (150, 230, 255), "pink": (255, 200, 255)}
_N2PC_COLOR_NUMBER = {"blue": 1, "pink": 2}
_N2PC_SIDE_NUMBER = {"left": 1, "right": 2}
_N2PC_GAP_NUMBER = {"top": 1, "bottom": 2}


def n2pc_event_code(target_color, target_side, target_gap):
    """Three digits: target colour (1 blue, 2 pink), side (1 left, 2 right),
    gap (1 top, 2 bottom)."""
    return (100 * _N2PC_COLOR_NUMBER[target_color]
            + 10 * _N2PC_SIDE_NUMBER[target_side]
            + _N2PC_GAP_NUMBER[target_gap])


def _n2pc_block(rng, target_color, n_trials, top_gap_proportion, isi_range):
    # Side and gap position are balanced over the block and shuffled separately.
    sides = rng.permutation(np.repeat(["left", "right"], [n_trials // 2, n_trials - n_trials // 2]))
    n_top = int(round(n_trials * top_gap_proportion))
    gaps = rng.permutation(np.repeat(["top", "bottom"], [n_top, n_trials - n_top]))
    return pd.DataFrame(
        dict(
            trial=np.arange(1, n_trials + 1),
            target_color=target_color,
            target_side=sides,
            target_gap=gaps,
            # Gap of the square in the other colour, on the opposite side.
            nontarget_gap=rng.choice(["top", "bottom"], n_trials),
            event_code=[n2pc_event_code(target_color, s, g) for s, g in zip(sides, gaps)],
            correct_button=[_N2PC_GAP_NUMBER[g] for g in gaps],
            isi=_isis(rng, isi_range, n_trials),
        )
    )


def n2pc_design(seed=None, block_order=None, trials_per_block=160, top_gap_proportion=0.5,
                isi_range=(0.9, 1.1)):
    """Two blocks of 160 search displays, one with each target colour.

    block_order: target colour of each block. By default blue and pink, in
        random order.
    """
    rng = _rng(seed)
    if block_order is None:
        block_order = rng.permutation(list(N2PC_COLORS)).tolist()
    blocks = []
    for number, target_color in enumerate(block_order, start=1):
        block = _n2pc_block(rng, target_color, trials_per_block, top_gap_proportion, isi_range)
        block.insert(0, "block", number)
        blocks.append(block)
    return pd.concat(blocks, ignore_index=True)


def n2pc_practice(seed=None, target_color="blue", n_trials=10, top_gap_proportion=0.5,
                  isi_range=(0.9, 1.1)):
    rng = _rng(seed)
    block = _n2pc_block(rng, target_color, n_trials, top_gap_proportion, isi_range)
    block.insert(0, "block", 0)
    return block


def n2pc_layout(seed, target_color, target_side, target_gap, nontarget_gap,
                items_per_side=12, box_width=2.5, box_height=5.0, box_offset=0.2,
                item_size=0.45, min_distance=0.1):
    """Positions, colours and gap sides of the squares in one search display.

    On each side of fixation the squares sit in 12 of the 15 cells of a
    3 x 5 grid, each moved at random within its cell. One square on the target
    side has the target colour, one on the other side has the other colour,
    and the rest are black with a gap on the left or right. Distances are in
    degrees of visual angle.

    Returns a list of dicts with keys ``x``, ``y``, ``color`` and ``gap``.
    """
    rng = _rng(seed)
    columns, rows = 3, 5
    cell_width, cell_height = box_width / columns, box_height / rows
    jitter_x = (cell_width - item_size - min_distance) / 2
    jitter_y = (cell_height - item_size - min_distance) / 2
    if jitter_x < 0 or jitter_y < 0:
        raise ValueError("The squares do not fit in the search area.")
    cells = [(box_offset + cell_width * (column + 0.5), box_height / 2 - cell_height * (row + 0.5))
             for column in range(columns) for row in range(rows)]
    other_color = [c for c in N2PC_COLORS if c != target_color][0]
    items = []
    for side, sign in (("left", -1), ("right", 1)):
        chosen = rng.permutation(len(cells))[:items_per_side]
        for position, cell in enumerate(chosen):
            x, y = cells[cell]
            item = dict(
                x=sign * x + rng.choice([-1, 1]) * jitter_x * rng.random(),
                y=y + rng.choice([-1, 1]) * jitter_y * rng.random(),
                color="black",
                gap=str(rng.choice(["left", "right"])),
            )
            if position == items_per_side - 1:
                if side == target_side:
                    item.update(color=target_color, gap=target_gap)
                else:
                    item.update(color=other_color, gap=nontarget_gap)
            items.append(item)
    return items


def n2pc_square_vertices(gap, size=0.45, gap_size=0.30, line_width=0.036):
    """Outline of a square with a gap in the middle of one side, as an open
    path of (x, y) points centred on zero.

    size is the outer width of the square and line_width the thickness of its
    outline, in the same units.
    """
    half = (size - 2 * line_width) / 2
    stub = max((2 * half - gap_size) / 2, 0.0)
    # Gap on the top side; the other sides are rotations of this path.
    path = np.array([[half - stub, half], [half, half], [half, -half],
                     [-half, -half], [-half, half], [-half + stub, half]])
    turns = {"top": 0, "left": 1, "bottom": 2, "right": 3}[gap]
    for _ in range(turns):
        path = path @ np.array([[0, 1], [-1, 0]])
    return path


# N400: word pair judgement
# -------------------------

def n400_word_lists():
    """The two word lists and the practice list, as tables with one related
    and one unrelated prime-target pair per row."""
    columns = ["related_prime", "related_target", "unrelated_prime", "unrelated_target"]
    return {name: pd.read_csv(path, sep="\t", header=None, names=columns, keep_default_na=False)
            for name, path in stimuli.n400_word_list_files().items()}


def n400_event_codes(relatedness, word_list):
    """(prime code, target code): word (1 prime, 2 target), relatedness
    (1 related, 2 unrelated), list number."""
    middle = 1 if relatedness == "related" else 2
    return 100 + 10 * middle + word_list, 200 + 10 * middle + word_list


def _n400_rows(pairs, rng, response_mapping, prime_isi_range, isi_range):
    trials = pd.DataFrame(pairs, columns=["word_list", "relatedness", "prime", "target"])
    for column in ("prime", "target"):
        trials[column] = trials[column].str.upper()
    codes = [n400_event_codes(r, l) for r, l in zip(trials["relatedness"], trials["word_list"])]
    trials["prime_code"] = [c[0] for c in codes]
    trials["event_code"] = [c[1] for c in codes]
    is_related = trials["relatedness"] == "related"
    trials["correct_button"] = np.where(is_related, response_mapping, _other(response_mapping))
    trials["prime_isi"] = _isis(rng, prime_isi_range, len(trials))
    trials["isi"] = _isis(rng, isi_range, len(trials))
    trials.insert(0, "trial", np.arange(1, len(trials) + 1))
    return trials


def n400_design(seed=None, list_order=None, pairs_per_condition=30, response_mapping=1,
                prime_isi_range=(0.9, 1.1), isi_range=(1.4, 1.6)):
    """120 word pairs: 30 related and 30 unrelated pairs from each of two lists.

    Each list is presented as a whole, and the two lists come in random order.
    As in the original, the first 30 pairs of each kind in a list are used.
    ``event_code`` is the code of the target word (the time-locking event) and
    ``prime_code`` that of the prime word.

    response_mapping: the button (1 or 2) that is correct for related pairs.
    """
    rng = _rng(seed)
    lists = n400_word_lists()
    if list_order is None:
        list_order = rng.permutation([1, 2]).tolist()
    pairs = []
    for word_list in list_order:
        words = lists["list%d" % word_list]
        if len(words) < pairs_per_condition:
            raise ValueError("Word list %d has fewer than %d pairs." % (word_list, pairs_per_condition))
        queues = {}
        for relatedness in ("related", "unrelated"):
            order = rng.permutation(pairs_per_condition)
            queues[relatedness] = words[[relatedness + "_prime", relatedness + "_target"]].values[order].tolist()
        for relatedness in rng.permutation(np.repeat(["related", "unrelated"], pairs_per_condition)):
            pairs.append([word_list, relatedness] + queues[relatedness].pop(0))
    trials = _n400_rows(pairs, rng, response_mapping, prime_isi_range, isi_range)
    trials.insert(0, "block", 1)
    return trials


def n400_practice(seed=None, n_trials=10, response_mapping=1,
                  prime_isi_range=(0.9, 1.1), isi_range=(1.4, 1.6)):
    rng = _rng(seed)
    words = n400_word_lists()["practice"]
    pool = [[0, relatedness] + pair
            for relatedness in ("related", "unrelated")
            for pair in words[[relatedness + "_prime", relatedness + "_target"]].values.tolist()]
    pairs = []
    while len(pairs) < n_trials:
        pairs.extend(pool[i] for i in rng.permutation(len(pool)))
    trials = _n400_rows(pairs[:n_trials], rng, response_mapping, prime_isi_range, isi_range)
    trials.insert(0, "block", 0)
    return trials


# Flankers: ERN and LRP
# ---------------------

_DIRECTION_NUMBER = {"left": 1, "right": 2}


def flankers_event_code(target, flankers):
    """Two digits: compatibility (1 compatible, 2 incompatible), then target
    direction (1 left, 2 right)."""
    return 10 * (1 if target == flankers else 2) + _DIRECTION_NUMBER[target]


def flankers_response_code(button, event_code):
    """The button pressed (1 left, 2 right) followed by the stimulus code, so
    111, 121, 212 and 222 are correct responses and 211, 221, 112 and 122 errors."""
    return 100 * button + event_code


def _flankers_conditions(per_condition):
    return [(target, flankers)
            for target, flankers in (("left", "left"), ("left", "right"),
                                     ("right", "right"), ("right", "left"))
            for _ in range(per_condition)]


def _flankers_rows(conditions, rng, isi_range):
    trials = pd.DataFrame(conditions, columns=["target", "flankers"])
    same = trials["target"] == trials["flankers"]
    trials["compatibility"] = np.where(same, "compatible", "incompatible")
    trials["event_code"] = [flankers_event_code(t, f) for t, f in conditions]
    trials["correct_button"] = [_DIRECTION_NUMBER[t] for t in trials["target"]]
    trials["isi"] = _isis(rng, isi_range, len(trials))
    trials.insert(0, "trial", np.arange(1, len(trials) + 1))
    return trials


def flankers_design(seed=None, n_blocks=10, trials_per_condition=10, isi_range=(1.2, 1.4)):
    """Ten blocks of 40 trials: 10 each of left and right targets with
    compatible and incompatible flankers, in random order."""
    rng = _rng(seed)
    conditions = _flankers_conditions(trials_per_condition)
    blocks = []
    for number in range(1, n_blocks + 1):
        order = rng.permutation(len(conditions))
        block = _flankers_rows([conditions[i] for i in order], rng, isi_range)
        block.insert(0, "block", number)
        blocks.append(block)
    return pd.concat(blocks, ignore_index=True)


def flankers_practice(seed=None, n_trials=10, trials_per_condition=10, isi_range=(1.2, 1.4)):
    """Practice trials, each drawn at random from the trials of a block."""
    rng = _rng(seed)
    conditions = _flankers_conditions(trials_per_condition)
    picks = rng.integers(0, len(conditions), n_trials)
    block = _flankers_rows([conditions[i] for i in picks], rng, isi_range)
    block.insert(0, "block", 0)
    return block


def flankers_feedback(error_rate, min_error_rate=0.10, max_error_rate=0.20):
    """Which message to show after a block: "speed_up" when there were too few
    errors, "slow_down" when there were too many, otherwise "ok"."""
    if error_rate < min_error_rate:
        return "speed_up"
    if error_rate > max_error_rate:
        return "slow_down"
    return "ok"
