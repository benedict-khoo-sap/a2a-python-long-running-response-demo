from enum import Enum
import logging
import sys

from a2a.server.apps import (
    A2AFastAPIApplication,
    A2ARESTFastAPIApplication,
    A2AStarletteApplication,
)
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    TransportProtocol,
)
import click
import uvicorn

from server.agent_executor import TheAgentExecutor


class ServerType(str, Enum):
    jsonrpc_starlette = "jsonrpc_starlette"
    jsonrpc_fastapi = "jsonrpc_fastapi"
    http_json = "http_json"


SUPPORTED_CONTENT_TYPES: list[str] = ["text", "text/plain"]

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@click.command()
@click.option("--host", "host", default="0.0.0.0")
@click.option("--port", "port", default=10000, type=int)
@click.option("--type", "server_type", default="jsonrpc_starlette")
def main(
    host: str,
    port: int,
    server_type: ServerType = ServerType.jsonrpc_starlette,
):
    print(f"Server config: host={host}, port={port}, server_type={server_type}")

    try:
        capabilities = AgentCapabilities(streaming=True)
        skill = AgentSkill(
            id="convert_currency",
            name="Currency Exchange Rates Tool",
            description="Helps with exchange values between various currencies",
            tags=["currency conversion", "currency exchange"],
            examples=["What is exchange rate between USD and GBP?"],
        )
        url = f"http://{host}:{port}/"

        transport_protocol: TransportProtocol
        match server_type:
            case ServerType.jsonrpc_fastapi | ServerType.jsonrpc_starlette:
                transport_protocol = TransportProtocol.jsonrpc
            case ServerType.http_json:
                transport_protocol = TransportProtocol.http_json
            case _:
                raise ValueError(f"Unexpected server type: {server_type}")

        agent_card = AgentCard(
            name="Currency Agent",
            description="Helps with exchange rates for currencies",
            url=url,
            version="1.0.0",
            default_input_modes=SUPPORTED_CONTENT_TYPES,
            default_output_modes=SUPPORTED_CONTENT_TYPES,
            capabilities=capabilities,
            skills=[skill],
            preferred_transport=transport_protocol,
            additional_interfaces=[
                AgentInterface(transport=transport_protocol, url=url)
            ],
        )

        agent_executor = TheAgentExecutor()
        request_handler = DefaultRequestHandler(
            agent_executor=agent_executor,
            task_store=InMemoryTaskStore(),
        )
        match server_type:
            case ServerType.jsonrpc_fastapi:
                server = A2AFastAPIApplication(
                    agent_card=agent_card, http_handler=request_handler
                )
            case ServerType.jsonrpc_starlette:
                server = A2AStarletteApplication(
                    agent_card=agent_card, http_handler=request_handler
                )
            case ServerType.http_json:
                server = A2ARESTFastAPIApplication(
                    agent_card=agent_card, http_handler=request_handler
                )
            case _:
                raise ValueError(f"Unexpected server type: {server_type}")

        app = server.build()
        uvicorn.run(app, port=port)

    except Exception as e:
        logger.error(f"An error occurred during server startup: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
