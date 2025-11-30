from core.orchestrator import AgentOrchestrator
import os

# Cible : Toujours notepad pour l'instant (fiable et présent)
target_bin = "C:\\Windows\\System32\\notepad.exe"
# Objectif : Un objectif typique de RE
goal = "Find where the file saving logic is located to intercept the content."

print(f"--- TEST FULL STACK: {os.path.basename(target_bin)} ---")

agent = AgentOrchestrator()
plan = agent.run(target_goal=goal, file_path=target_bin)

print("\n[+] Fin du test Orchestrateur.")
