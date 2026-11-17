# Experimental Configuration

Configuration used in the experiments (for the paper's *Experimental Setup* section).

## Target model

| Item | Value |
|---|---|
| Model | Llama 3.2 3B Instruct |
| Ollama tag | `llama3.2:3b` |
| Ollama ID | `a80c4f17acd5` |
| Architecture | llama |
| Parameters | 3.2B |
| Quantization | Q4_K_M (4-bit) |
| Context window | 4,096 tokens (model supports 131,072; reduced to fit 6 GB of VRAM) |
| Temperature | 0 |
| Seed | _TBD_ |
| License | Llama 3.2 Community License |

## Software

| Item | Value |
|---|---|
| Ollama | 0.40.16 (llama.cpp backend) |
| Python | 3.11.4 |
| Libraries | see `requirements.txt` |

## Hardware

All experiments run on a single machine.

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 5800H |
| RAM | 16 GB |
| GPU | NVIDIA RTX 3060 Laptop, 6 GB VRAM |
| OS | Windows |
| Model memory (`ollama ps`) | 2.6 GB, 100% GPU |