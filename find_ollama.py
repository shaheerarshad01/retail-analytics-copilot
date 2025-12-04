import pkgutil
import dspy
import inspect

def find_ollama(package):
    for importer, modname, ispkg in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
        try:
            module = __import__(modname, fromlist="dummy")
            for name, obj in inspect.getmembers(module):
                if "Ollama" in name and inspect.isclass(obj):
                    print(f"Found {name} in {modname}")
        except Exception as e:
            pass

find_ollama(dspy)
