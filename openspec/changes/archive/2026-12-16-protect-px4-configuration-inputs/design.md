# Design

## Context

The PX4 ownership boundary moved from the audit's `run_state.py` location to `px4_supervisor.py`. `px4_initializer` resolves plan paths but does not compare them with `args.root`. `RunDirectory` can archive `work/` and recreate `tmp/` and `children/`.

## Goals / Non-Goals

**Goals:** Match the existing ArduPilot input-under-root rule. **Non-goals:** reject every common ancestor, redesign mounts, change unrelated ArduPilot path policy or promise protection against concurrent filesystem replacement.

## Decisions

Share a small side-effect-free path predicate in `docker/run_state.py`, already installed in both families. Use resolved `Path` containment, not string prefixes. Keep family-specific configuration errors. Use it in `sitl_config.py` without narrowing its checked inputs, and in PX4 initialization for the config directory and each selected plan resolved relative to it. Reuse uploader path rules; pass the checked absolute paths onward. Check before any `RunDirectory` entry, even for validation-only or resume. Leave the healthcheck fast path alone.

Retain the separate JSBSim guards for external status and catalog overlap in either direction. Local generated physics status is owned output, not a selected input.

## Risks / Trade-offs

Rejecting a config directory that is merely a parent of a run would reject previously valid layouts; check actual selected files as well as the directory instead. For affected users, copy inputs to a separate read-only location and update paths before restarting. Roll back with the previous image while keeping inputs separate; no volume reset.
