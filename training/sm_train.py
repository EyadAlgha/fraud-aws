import os
 
from train import train_model
from inference import save_model
 
INPUT_DIR = "/opt/ml/processing/input"
OUTPUT_DIR = "/opt/ml/processing/output"
 
 
def main():
    model, metrics, silhouette = train_model(path=INPUT_DIR)
    save_model(model, os.path.join(OUTPUT_DIR, "fraud_model.joblib"))
 
    print(f"Test Precision/Recall/F1: {metrics['precision']:.3f} / {metrics['recall']:.3f} / {metrics['f1']:.3f}")
    print(f"Train silhouette: {silhouette:.3f}")
 
 
if __name__ == "__main__":
    main()