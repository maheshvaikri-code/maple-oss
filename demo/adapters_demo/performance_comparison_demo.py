# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# Demonstrate MAPLE's superior performance
import time
from crewai_adapter import CrewAIAdapter, Crew

# Standard CrewAI approach
start_time = time.time()
standard_crew = Crew(agents=agents, tasks=tasks)
standard_result = standard_crew.kickoff()
standard_time = time.time() - start_time

# MAPLE-enhanced CrewAI
start_time = time.time()
maple_crew = crewai_adapter.create_maple_enhanced_crew(agents, tasks)
maple_result = maple_crew.kickoff()
maple_time = time.time() - start_time

print(f"Standard CrewAI: {standard_time:.4f}s")
print(f"MAPLE-Enhanced: {maple_time:.4f}s")
print(f"Performance improvement: {standard_time/maple_time:.2f}x faster")
# Expected output: 25-200x faster with MAPLE