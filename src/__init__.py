"""StockPilot."""
import warnings

# Avertissement interne a pandas avec les versions recentes de NumPy, sans effet ici
warnings.filterwarnings("ignore", message=".*generic.*unit.*", category=DeprecationWarning)
