`model.onnx` is [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
by the sentence-transformers project, under the Apache License 2.0. It was changed: the weights
are stored in 8 bits (onnxruntime `quantize_dynamic`, per channel). `vocab.txt` is unchanged.
`passages.npz` holds one vector per passage in `corpus/emory`, made by `python -m policy_qa.meaning`.
