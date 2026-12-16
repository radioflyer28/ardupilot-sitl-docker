# Proposal

## Why

M1 / F08: At `c43babe`, the release helper passes `WAF_TARGET=plane` for a Plane image, but the independent runtime stage still sets `VEHICLE=ArduCopter` and `FRAME=quad`. An unconfigured launch can request a binary the image never built.

## What Changes

- Default each single-target image to its built vehicle and the default frame supplied by its packaged metadata. Cover Copter, Plane, Rover and Sub.
- Preserve explicit CLI and environment precedence, standard multi-target defaults and the existing Copter-oriented Compose examples.
- Explain how older images and explicit `env.list` settings affect selection.

## Capabilities

### New Capabilities

- `ardupilot-image-defaults`: target-consistent managed defaults for prebuilt ArduPilot images.

### Modified Capabilities

None.

## Impact

ArduPilot Dockerfile, resolver, packaging tests and examples. Existing tags, archive names, build invocations and binary sets stay unchanged. No upstream edits, runtime compilation, support claims for new firmware or extension of JSBSim beyond Copter/quad.
