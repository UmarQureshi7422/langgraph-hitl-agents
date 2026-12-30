"""Supervisor-based multi-agent workflow with human approval (LangGraph)."""
import ast
import json
import operator
import os
import re
import sqlite3
import urllib.request
from typing import Annotated, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.USub: operator.neg}


class State(TypedDict):
    """Custom state schema shared by all agents."""
    tasks: list[str]                          # steps still to do
    route: str                                # agent chosen by the supervisor
    records: dict[str, str]                   # sample data
    log: Annotated[list[str], operator.add]   # appended to by every node


def supervisor(state: State):
    if not state["tasks"]:
        return {"route": "done"}
    task = state["tasks"][0].lower()
    if re.match(r"(send|email|delete)\b", task):
        route = "action"
    elif re.search(r"\bpost\s*\d+", task):
        route = "research"
    elif re.search(r"\d\s*\)*\s*[+\-*/]", task):
        route = "math"
    else:
        route = "help"
    return {"route": route, "log": [f"Supervisor sent '{state['tasks'][0]}' to the {route} agent"]}


def finish(state: State, message: str, **changes):
    return {"tasks": state["tasks"][1:], "log": [message], **changes}


def calculate(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](calculate(node.left), calculate(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](calculate(node.operand))
    raise ValueError("unsupported expression")


def math_agent(state: State):
    match = re.search(r"[\d(\-][\d\s.+\-*/()]*", state["tasks"][0])
    try:
        expression = match.group().strip()
        return finish(state, f"Math agent: {expression} = {calculate(ast.parse(expression, mode='eval').body)}")
    except Exception as exc:
        return finish(state, f"Math agent failed: {exc}")


def research_agent(state: State):
    number = re.search(r"post\s*(\d+)", state["tasks"][0], re.I).group(1)
    try:
        url = f"https://jsonplaceholder.typicode.com/posts/{number}"
        request = urllib.request.Request(url, headers={"User-Agent": "student-agent"})
        with urllib.request.urlopen(request, timeout=8) as response:
            title = json.load(response)["title"]
        return finish(state, f"Research agent: post {number} is titled '{title}'")
    except Exception as exc:
        return finish(state, f"Research agent failed: {exc}")


def action_agent(state: State):
    """Critical tools. Nothing happens before interrupt() returns an approval."""
    task = state["tasks"][0]
    delete = re.match(r"delete (?:record )?(\w+)$", task, re.I)
    email = re.match(r"(?:send )?email (?:to )?(\S+@\S+)\s+(.+)", task, re.I)
    if delete:
        key = delete.group(1)
        if key not in state["records"]:
            return finish(state, f"Action agent: there is no record {key}")
        question = f"Delete record {key} ({state['records'][key]})?"
    elif email:
        question = f"Send email to {email.group(1)} saying '{email.group(2)}'?"
    else:
        return finish(state, "Action agent: use 'delete record 2' or 'email a@b.com your message'")

    if interrupt(question) is not True:
        return finish(state, f"Rejected by user. Nothing was done: {task}")
    if delete:
        records = {k: v for k, v in state["records"].items() if k != key}
        return finish(state, f"Approved. Deleted record {key}", records=records)
    return finish(state, f"Approved. Email to {email.group(1)} sent (simulated)")


def help_agent(state: State):
    return finish(state, "I can do sums, fetch 'post 1', 'delete record 2' or "
                         "'email a@b.com hello'. Join steps with 'then'.")


def build_graph(path=None):
    path = path or os.getenv("CHECKPOINT_DB") or (
        "/tmp/checkpoints.db" if os.getenv("VERCEL") else "checkpoints.db")
    saver = SqliteSaver(sqlite3.connect(path, check_same_thread=False))
    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor)
    agents = {"math": math_agent, "research": research_agent,
              "action": action_agent, "help": help_agent}
    for name, node in agents.items():
        graph.add_node(name, node)
        graph.add_edge(name, "supervisor")
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", lambda s: s["route"],
                                {**{n: n for n in agents}, "done": END})
    return graph.compile(checkpointer=saver)


def view(graph, thread_id):
    """Current log and any pending approval, read from the checkpoint."""
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    pending = [i.value for t in snapshot.tasks for i in t.interrupts]
    return {"thread_id": thread_id, "log": snapshot.values.get("log", []),
            "approval": pending[0] if pending else None,
            "found": bool(snapshot.values)}


def start(graph, thread_id, text):
    tasks = [t.strip() for t in re.split(r"\bthen\b", text, flags=re.I) if t.strip()]
    records = {"1": "Ali, student", "2": "Sara, student", "3": "Old test entry"}
    graph.invoke({"tasks": tasks, "route": "", "records": records, "log": []},
                 {"configurable": {"thread_id": thread_id}})
    return view(graph, thread_id)


def resume(graph, thread_id, approved):
    if not view(graph, thread_id)["approval"]:
        raise LookupError("No approval is waiting. Run the task again.")
    graph.invoke(Command(resume=approved), {"configurable": {"thread_id": thread_id}})
    return view(graph, thread_id)
