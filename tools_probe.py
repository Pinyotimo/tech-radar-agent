import os, sys
sys.path.insert(0, os.getcwd())
import agent
out = agent.collect_community()
for k, v in out.items():
    print("DEVTO", k, len(v), "|", (v[0]["title"][:60] if v else "-"), "| week" if k in agent.collect_community.week else "")
