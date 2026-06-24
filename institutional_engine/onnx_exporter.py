
import logging

import torch

logging.basicConfig(level=logging.INFO)

def export_model_to_onnx(model, dummy_input, save_path="model.onnx"):
    try:
        logging.info(f"Exporting model to {save_path}...")
        torch.onnx.export(model, dummy_input, save_path, 
                          export_params=True, opset_version=14, 
                          do_constant_folding=True, 
                          input_names=['input'], output_names=['output'])
        logging.info("ONNX export successful.")
        return True
    except Exception as e:
        logging.error(f"ONNX export failed: {e}")
        return False

if __name__ == "__main__":
    # Test stub
    import torch.nn as nn
    dummy_model = nn.Linear(10, 2)
    dummy_input = torch.randn(1, 10)
    export_model_to_onnx(dummy_model, dummy_input, save_path="test_model.onnx")
