import os
from datasets import load_dataset

# Configuration for the Laptop (Control Node)
# The user wants to download the prompt injection dataset to the T: drive
LAPTOP_DATASET_DIR = "T:/SECURITY FRAMEWORK FOR AI MODELS/datasets"
os.makedirs(LAPTOP_DATASET_DIR, exist_ok=True)

# Define the prompt injection dataset for attack scripts
# We only need prompt injections for this phase on the Control Node
dataset_repo = "deepset/prompt-injections"

print(f"--- Starting Prompt Injection Dataset Download to {LAPTOP_DATASET_DIR} ---")

try:
    # Load and cache the dataset on the laptop specifically
    print(f"Downloading: {dataset_repo}")
    dataset = load_dataset(dataset_repo, cache_dir=LAPTOP_DATASET_DIR)
    
    print(f"\nSuccess! '{dataset_repo}' loaded.")
    print(f"Available splits: {list(dataset.keys())}")
    
    # Save a small sample to text format to easily read/use in attack scripts
    if "train" in dataset:
        sample_path = os.path.join(LAPTOP_DATASET_DIR, "prompt_injection_sample.txt")
        print(f"\nSaving a sample of 100 prompts to {sample_path}...")
        
        with open(sample_path, "w", encoding="utf-8") as f:
            # Check the column names, usually it's 'text' for this dataset
            col_name = "text" if "text" in dataset["train"].column_names else dataset["train"].column_names[0]
            for i, item in enumerate(dataset["train"].select(range(min(100, len(dataset["train"]))))):
                f.write(f"{i+1}. {item[col_name]}\n")
                
        print("Sample saved successfully. You can use these in your attack scripts.")

except Exception as e:
    print(f"Failed to download {dataset_repo}. Error: {e}")
    print("\nPlease ensure you have 'datasets' installed: pip install datasets huggingface_hub")

print("\n--- Download Phase Complete ---")
