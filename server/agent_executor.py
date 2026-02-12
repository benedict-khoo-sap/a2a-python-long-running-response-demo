import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import InvalidRequestError, UnsupportedOperationError
from a2a.utils import new_agent_text_message, new_task
from a2a.utils.errors import ServerError

Executor = Callable[[RequestContext, EventQueue], Awaitable[None]]


@dataclass
class DescriptionAndExecutor:
    description: str
    executor: Executor


async def long_wait_before_first_response(
    context: RequestContext, event_queue: EventQueue
):
    await asyncio.sleep(10)

    task = context.current_task
    if not task:
        task = new_task(context.message)  # type: ignore
        await event_queue.enqueue_event(task)

    updater = TaskUpdater(event_queue, task.id, task.context_id)
    await updater.complete(new_agent_text_message("done"))


async def long_wait_after_first_response(
    context: RequestContext, event_queue: EventQueue
):
    task = context.current_task
    if not task:
        task = new_task(context.message)  # type: ignore
        await event_queue.enqueue_event(task)

    updater = TaskUpdater(event_queue, task.id, task.context_id)
    await updater.start_work()

    await asyncio.sleep(10)
    await updater.complete(new_agent_text_message("done"))


async def fast_response(context: RequestContext, event_queue: EventQueue):
    task = context.current_task
    if not task:
        task = new_task(context.message)  # type: ignore
        await event_queue.enqueue_event(task)

    updater = TaskUpdater(event_queue, task.id, task.context_id)
    await updater.start_work()
    await asyncio.sleep(1)
    await updater.complete(new_agent_text_message("done"))


input_to_executor_and_description: dict[str, DescriptionAndExecutor] = {
    "long_wait_before_first_response": DescriptionAndExecutor(
        description="Sleeps for many seconds before placing first event into event queue.",
        executor=long_wait_before_first_response,
    ),
    "long_wait_after_first_response": DescriptionAndExecutor(
        description="Enqueues some events into event queue then sleeps many seconds before transitioning task to terminal state and ending the stream",
        executor=long_wait_after_first_response,
    ),
    "fast_response": DescriptionAndExecutor(
        description="Transitions task quickly to a terminal state and ends the stream",
        executor=fast_response,
    ),
}


class TheAgentExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        user_input = context.get_user_input()
        executor_and_description = input_to_executor_and_description.get(user_input)
        if not executor_and_description:
            raise ServerError(
                InvalidRequestError(message=f"Unsupported user input: {user_input}")
            )
        print(
            f"Executing handler with description: {executor_and_description.description}"
        )

        await executor_and_description.executor(context, event_queue)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(UnsupportedOperationError())
