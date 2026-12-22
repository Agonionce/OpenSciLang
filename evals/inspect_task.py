"""Run one unscored Inspect AI generation per OpenSciLang L2–L4 task."""

import argparse
from importlib.metadata import version
from pathlib import Path

from anyio import fail_after
from httpx import TimeoutException
from inspect_ai import Task, eval as inspect_eval, task
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput, ModelUsage, get_model
from inspect_ai.solver import Generate, Solver, TaskState, solver

if __package__:
    from .export_inspect import line, questions
else:
    from export_inspect import line, questions

INSPECT_VERSION = "0.3.298"


def mock_output(*args):
    # Explicit mock usage avoids a tokenizer download on a fresh machine.
    output = ModelOutput.from_content(model="mockllm", content="Mock reply")
    output.usage = ModelUsage()
    return output


@solver
def first_reply(receipts: str) -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if (state.epoch != 1 or state.tools or len(state.messages) != 1
                or state.messages[0].role != "user" or state.messages[0].text != state.input):
            raise ValueError("Expected a single user prompt, no tools and epoch 1")
        record = dict(id=state.sample_id, epoch=state.epoch, input=state.input,
                      metadata=dict(state.metadata))
        try:
            with fail_after(180):
                state = await generate(state, tool_calls="none", cache=False,
                                       max_retries=0, num_choices=1)
        except (TimeoutError, TimeoutException):
            record["error"] = "timeout"
        except Exception:
            # Do not put provider exceptions or credentials in a participant's reply.
            record["error"] = "error"
        else:
            if len(state.output.choices) != 1 or state.output.message.tool_calls:
                raise ValueError("Expected exactly one assistant answer and no tool calls")
            # Only visible text. Never save the message object, reasoning or raw API body.
            record["reply"] = state.output.message.text
        with Path(receipts).open("ab") as file:
            file.write(line(record))
        return state

    return solve


@task
def openscilang(lang: str, receipts: str) -> Task:
    return Task(dataset=[Sample(**q) for q in questions(lang)],
                solver=first_reply(receipts), epochs=1)


def run(lang, directory, model="mockllm/model"):
    if version("inspect-ai") != INSPECT_VERSION:
        raise ValueError(f"Requires inspect-ai=={INSPECT_VERSION}")
    if lang not in ("en", "zh"):
        raise ValueError("Use en or zh / 请选择 en 或 zh")
    if isinstance(model, str) and ("," in model or not model.strip()):
        raise ValueError("Choose exactly one model / 只可指定一个模型")
    raw_dir = Path(directory)
    if raw_dir.is_symlink() or raw_dir.exists():
        raise FileExistsError(f"Directory already exists / 目录已存在: {raw_dir}")
    directory = raw_dir.resolve()
    if isinstance(model, str):
        model = (get_model(model, custom_outputs=mock_output)
                 if model == "mockllm/model" else get_model(model))
    receipts = directory / "receipts.jsonl"
    evaluation = openscilang(lang, str(receipts))
    directory.mkdir(parents=True, exist_ok=False)
    receipts.touch(exist_ok=False)
    logs = inspect_eval(
        evaluation, model=model, epochs=1,
        max_samples=1, retry_on_error=0, max_retries=0, score=False,
        log_dir=str(directory / "inspect"), log_samples=False,
        log_realtime=False, log_model_api=False, display="none",
    )
    if len(logs) != 1 or logs[0].status != "success":
        raise RuntimeError("Run incomplete / 评测未完成")
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang", choices=["en", "zh"])
    parser.add_argument("directory", type=Path, help="New local directory / 新建的本地目录")
    parser.add_argument("--model", default="mockllm/model", help="One Inspect model ID")
    args = parser.parse_args()
    try:
        print(run(args.lang, args.directory, args.model))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
