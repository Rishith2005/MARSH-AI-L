import os
from datasets import load_dataset

# Configuration
# The user wants to use 300GB E: drive for the server/datasets
# This script is meant to be run on the Desktop PC (Target Node)
SERVER_CACHE_DIR = "E:/AI_Lab/Datasets_Cache"
os.makedirs(SERVER_CACHE_DIR, exist_ok=True)

# Define the security datasets to import from Hugging Face
datasets_to_download = {
    "Prompt Injection": "deepset/prompt-injections",
    "Jailbreak & Toxicity": "lmsys/toxic-chat",
    # Note: For data poisoning, researchers often use standard datasets (like IMDb or IMDB-binary) 
    # and poison them manually, or use specific benchmark datasets. We will use a baseline here.
    "Baseline Red-Teaming": "Anthropic/hh-rlhf"
}

print(f"--- Starting Dataset Ingestion to {SERVER_CACHE_DIR} ---")

for category, repo_id in datasets_to_download.items():
    print(f"\n[{category}] Downloading: {repo_id}")
    try:
        # Load and cache the dataset on the E: drive
        dataset = load_dataset(repo_id, cache_dir=SERVER_CACHE_DIR)
        print(f"Success! {repo_id} loaded.")
        print(f"Available splits: {list(dataset.keys())}")
    except Exception as e:
        print(f"Failed to download {repo_id}. Error: {e}")

print("\n--- Dataset Ingestion Complete ---")
print("All datasets have been securely cached on the E: drive.")
