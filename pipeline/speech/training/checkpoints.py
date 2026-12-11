"""Turns an accelerate training checkpoint into a standalone ``VitsModel`` (re-applies then removes weight norm) and
selects the best checkpoint by validation CER."""
