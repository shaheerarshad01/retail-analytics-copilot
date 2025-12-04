import pkgutil
import dspy

print("Modules in dspy:")
for importer, modname, ispkg in pkgutil.walk_packages(dspy.__path__, dspy.__name__ + "."):
    print(modname)
