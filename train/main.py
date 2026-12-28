"""Step 10. Expose individual phases and complete runs from the command line.

Plan
    Use argparse in main() for collect, verify, update, run and resume.
    Load TrainConfig once, then dispatch to TrainingLoop. Keep model loading
    and sandbox setup inside the requested phase.

Dependencies
    config.load_config, orchestration.loop.TrainingLoop and argparse.

Inputs and outputs
    Accept a config path plus a batch or experiment identifier. Print the
    resulting artifact location and return a failure code on errors.

Check
    Use a fake loop to test argument parsing and dispatch without a GPU.
"""
