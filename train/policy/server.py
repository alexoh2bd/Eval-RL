"""Step 5. Own the lifecycle of the inference process on the shared GPU.

Plan
    PolicyServer.start(), wait_until_ready() and stop() should launch vLLM,
    check the served version and release GPU memory before training.

Dependencies
    ModelConfig, the vLLM server process and a health-check client.

Inputs and outputs
    Accept a policy version and inference weights. Return the endpoint and
    served model identifier for rollout.client.InferenceClient.

Check
    Test startup failure, readiness timeout and restart with a new version.
"""
