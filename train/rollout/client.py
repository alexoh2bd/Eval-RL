"""Step 5. Capture one model invocation before agent-side tool parsing.

Plan
    InferenceClient.generate() sends the current conversation and sampling
    settings. Record the actual prompt IDs, generated IDs, selected-token
    log probabilities and finish reason in a Turn.

Dependencies
    PolicyServer endpoint, RolloutConfig, Turn and an async HTTP client.

Inputs and outputs
    Return the Turn and assistant response for the controller. Preserve
    raw generated tokens even if the tool parser changes the visible text.

Check
    Test concurrent requests and reject missing or misaligned token data.
"""
