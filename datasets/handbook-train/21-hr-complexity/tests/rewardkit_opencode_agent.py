"""Rewardkit agent-judge backend for OpenCode; copied into each task's tests/.

Rewardkit imports every .py in the tests dir before building judges, so this
registers an "opencode" agent usable as `judge = "opencode"` in judge.toml.
OpenCode's built-in openai provider takes its endpoint and key from
OPENAI_BASE_URL / OPENAI_API_KEY at run time; the judge model comes from
judge.toml, overridable with `--ve REWARDKIT_MODEL=openai/<model>`.
"""

import json
import tempfile

from rewardkit.agents import AgentCLI, register_agent


class OpenCodeCLI(AgentCLI):
    name = "opencode"
    cli_name = "opencode"
    install_script = "npm install -g opencode-ai@1.18.31 && opencode --version"

    def build_command(self, prompt, schema, allowed_tools=()):
        # OpenCode has no output-schema flag; spell the required shape out in
        # the prompt and let rewardkit's JSON extraction parse the reply.
        prompt = (
            prompt
            + "\n\nYour final message must be exactly one JSON object matching this "
            + "JSON Schema, with no surrounding prose or code fences:\n"
            + json.dumps(schema)
        )
        # OpenCode keeps session state in a SQLite db under XDG_DATA_HOME;
        # concurrent runs sharing it fail with "database is locked". Give each
        # run its own data dir (config in XDG_CONFIG_HOME is untouched) so
        # batched judge runs can execute in parallel.
        data_dir = tempfile.mkdtemp(prefix="opencode-judge-")
        return [
            "env",
            f"XDG_DATA_HOME={data_dir}",
            "opencode",
            "run",
            "--format=json",
            "--dangerously-skip-permissions",
            prompt,
        ]

    def model_args(self, model):
        return [f"--model={model}"]

    def parse_output(self, raw):
        texts = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "text":
                text = event.get("part", {}).get("text", "")
                if text:
                    texts.append(text)
        return texts[-1] if texts else raw


register_agent(OpenCodeCLI)
