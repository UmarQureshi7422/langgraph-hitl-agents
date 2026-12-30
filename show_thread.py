import agents

graph = agents.build_graph()
thread_id = "viva-1"

if not agents.view(graph, thread_id)["found"]:
    print(agents.start(graph, thread_id, "delete record 2"))
else:
    print(agents.view(graph, thread_id))
    answer = input("Approve? (y/n): ")
    print(agents.resume(graph, thread_id, answer == "y"))