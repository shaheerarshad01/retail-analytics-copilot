import dspy
if hasattr(dspy, 'LM'):
    print("dspy.LM exists")
    try:
        lm = dspy.LM(model="ollama/phi3.5", api_base="http://localhost:11434")
        print("Successfully created dspy.LM with ollama")
    except Exception as e:
        print(f"Failed to create dspy.LM: {e}")
else:
    print("dspy.LM does not exist")
