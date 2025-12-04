import dspy
try:
    print(f"DSPy Version: {dspy.__version__}")
except:
    print("DSPy Version: unknown")

print("Attributes in dspy:")
for x in dir(dspy):
    if 'ollama' in x.lower():
        print(f" - {x}")
