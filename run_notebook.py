"""Execute and save the notebook using this project's registered .venv kernel."""
from pathlib import Path
import nbformat
from nbclient import NotebookClient

root = Path(__file__).resolve().parent
path = root / 'credit_card_approval.ipynb'
notebook = nbformat.read(path, as_version=4)
try:
    NotebookClient(notebook, timeout=1800, kernel_name='creditlens',
                   resources={'metadata': {'path': str(root)}}).execute()
finally:
    # Preserve actual displayed outputs, including any error, for inspection.
    nbformat.write(notebook, path)
print('Notebook executed and saved:', path)
