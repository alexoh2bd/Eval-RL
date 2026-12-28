"""Steps 4 and 8. Load the same Qwen base and tokenizer for both phases.

Plan
    ModelLoader.load_tokenizer() pins the revision and chat template.
    ModelLoader.load_for_training() freezes base and vision parameters,
    then initializes or restores the trainable text adapter.

Dependencies
    ModelConfig, LoRAConfig, Transformers, PyTorch and PEFT.

Inputs and outputs
    Convert a model revision and optional adapter path into a tokenizer
    and model. Expose the trainable parameter count for diagnostics.

Check
    Verify stable tokenization on a tool call and only adapter gradients.
"""
