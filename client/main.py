import asyncio
import uuid

from a2a.client import A2ACardResolver, Client, ClientConfig, ClientFactory
from a2a.types import (
    Message,
    Part,
    Role,
    Task,
    TaskQueryParams,
    TaskState,
    TextPart,
    TransportProtocol,
)
import asyncclick as click
import httpx
from server.agent_executor import input_to_executor_and_description


def is_task_in_progress(task: Task):
    return task.status.state not in (
        TaskState.input_required,
        TaskState.failed,
        TaskState.canceled,
        TaskState.completed,
        TaskState.rejected,
    )


async def connect(host: str, port: int, force_polling: bool = False) -> Client:
    async with httpx.AsyncClient() as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=f"http://{host}:{port}",
        )
        agent_card = await resolver.get_agent_card()

    client_factory = ClientFactory(
        config=ClientConfig(
            streaming=not force_polling,
            polling=True,
            supported_transports=[
                TransportProtocol.jsonrpc,
                TransportProtocol.http_json,
            ],
        ),
    )
    return client_factory.create(agent_card)


@click.command()
@click.option("--host", "host", default="127.0.0.1")
@click.option("--port", "port", default=10000, type=int)
@click.option("--force-polling", "force_polling", is_flag=True, default=False)
async def main(host: str, port: int, force_polling: bool):
    print("=" * 60)
    print("Welcome to the A2A Demo Agent!")
    print("=" * 60)
    print("Valid inputs with descriptions of server behavior:")
    for i, (available_input, val) in enumerate(input_to_executor_and_description.items()):
        print(f"{i+1}. {available_input}: {val.description}")
    print("Type 'quit' or 'exit' to end the conversation.\n")

    # Generate a unique context ID for this conversation session
    context_id = str(uuid.uuid4())
    print(f"Client config: host={host}, port={port}, force_polling={force_polling}")
    a2a_client = await connect(host=host, port=port, force_polling=force_polling)

    while True:
        # Get user input
        try:
            user_input = input("\nInput: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nGoodbye!")
            break

        # Check for exit commands
        if user_input.lower() in ["quit", "exit", "bye"]:
            print("\nGoodbye!")
            break

        # Skip empty input
        if not user_input:
            continue

        # Stream the agent's response
        try:
            message_id = str(uuid.uuid4())
            request = Message(
                role=Role.user,
                message_id=message_id,
                context_id=context_id,
                parts=[Part(TextPart(text=user_input))],
            )
            i = 0

            task: Task | None = None

            async for chunk in a2a_client.send_message(request):
                print(f"=== AGENT RESPONSE CHUNK {i} ===")
                i += 1
                if isinstance(chunk, Message):
                    print("=== MESSAGE ===")
                    print(f"{chunk.model_dump_json()}")
                else:
                    task, update = chunk
                    print("=== TASK ===")
                    print(f"{task.model_dump_json()}")
                    if update:
                        print("\n\n=== UPDATE ===")
                        print(f"{update.model_dump_json()}")

                print("\n\n")

            if task:
                i = 0
                while is_task_in_progress(task):
                    task = await a2a_client.get_task(TaskQueryParams(id=task.id))
                    await asyncio.sleep(2)
                    print(f"=== TASK AT POLL ATTEMPT {i} ===")
                    i += 1
                    print(f"{task.model_dump_json()}")
                    print("\n\n")
                if i > 0:
                    print("DONE POLLING\n")

        except Exception as e:
            print(f"\n\nError: {e}")
            print("Something went wrong. Please try again.")


if __name__ == "__main__":
    asyncio.run(main())
