# ── R4-fix 0  Helpers shared by the fix cells (run once, after Sec. 12b) ───────────────────
# The R4 notebook hashes the source of the model / data / attack cells into every checkpoint
# folder name, so changed code can never silently resume an old checkpoint. The fix cells below
# change that code, so they fold their own source into the same hash. Re-running a fix cell is
# safe: the hash is rebuilt from the original value, not chained again.
import hashlib

FIX_BASE_HASH = globals().get("FIX_BASE_HASH", {})     # name -> (original hash, patched hash)

def _this_cell_source():
    try:
        return get_ipython().user_ns["In"][-1]
    except Exception:
        return None

def extend_code_hash(name, tag):
    """Fold the source of the running cell (or `tag` outside IPython) into CODE_REGISTRY[name]."""
    current = CODE_REGISTRY.get(name, "missing")
    base, patched = FIX_BASE_HASH.get(name, (None, None))
    if current != patched:                            # first run, or the original cell was re-run
        base = current
    src = _this_cell_source() or tag
    new = hashlib.sha1(f"{base}|{tag}|{src}".encode()).hexdigest()[:12]
    FIX_BASE_HASH[name] = (base, new)
    CODE_REGISTRY[name] = new
    return new

def add_stage_keys(stage, keys):
    """Make new CFG keys part of the run identity of `stage` (and therefore of every later stage)."""
    for k in keys:
        if k not in STAGE_KEYS[stage]:
            STAGE_KEYS[stage].append(k)

print("fix helpers ready")
