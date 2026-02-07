# Local Transcription Models Research (2025)

Research into the best local ASR models for note-taking applications, comparing alternatives to faster-whisper.

## Current State: faster-whisper

**Current implementation uses:**
- Model: faster-whisper with OpenAI Whisper
- Default: small.en (~466M params, ~1GB on disk with int8)
- Pros: Well-established, good accuracy, CTranslate2 optimization
- Cons: Can be slow on CPU, large model size, memory intensive

## Top Alternatives for Note-Taking

### 1. 🏆 **Moonshine Tiny** (RECOMMENDED - Ultra Lightweight)

| Spec | Value |
|------|-------|
| **Parameters** | 27M (17x smaller than Whisper small!) |
| **Model Size** | ~110 MB |
| **Speed** | Extremely fast on CPU |
| **WER (LibriSpeech)** | Competitive with Whisper base |
| **Developer** | Useful Sensors |
| **Released** | October 2024 |

**Pros:**
- Tiny 27M parameters - runs great on CPU
- Only ~110MB download
- Optimized for real-time/live transcription
- Made specifically for edge devices
- Hugging Face Transformers native support

**Cons:**
- English only (for now)
- Newer model, less community adoption
- May not handle accents as well as Whisper

**Installation:**
```bash
pip install transformers datasets[audio]
```

**Usage:**
```python
from transformers import MoonshineForConditionalGeneration, AutoProcessor

model = MoonshineForConditionalGeneration.from_pretrained('UsefulSensors/moonshine-tiny')
processor = AutoProcessor.from_pretrained('UsefulSensors/moonshine-tiny')
```

**Hugging Face:** https://huggingface.co/UsefulSensors/moonshine-tiny

---

### 2. 🥈 **NVIDIA Parakeet TDT 0.6B** (Best for Accuracy)

| Spec | Value |
|------|-------|
| **Parameters** | 600M |
| **Model Size** | ~2.4 GB |
| **Speed** | Very fast (RTFx 3380 with batching) |
| **WER (Avg)** | 6.05% (better than Whisper medium!) |
| **Developer** | NVIDIA NeMo |
| **Released** | May 2025 |

**Pros:**
- **State-of-the-art accuracy** - tops Hugging Face ASR Leaderboard
- Supports punctuation & capitalization natively
- Word-level timestamps
- Handles 24-minute segments in single pass
- Optimized for GPU but works on CPU
- Commercial use allowed (CC-BY-4.0)

**Cons:**
- Requires NVIDIA NeMo ( heavier dependency)
- Larger than Moonshine
- English only (v2), v3 has 25 European languages

**Key Features for Note-Taking:**
- Excellent punctuation (important for structured notes)
- Accurate timestamps for linking to audio
- Robust on spoken numbers and diverse audio

**Installation:**
```bash
pip install nemo_toolkit["asr"]
```

**Usage:**
```python
import nemo.collections.asr as nemo_asr
asr_model = nemo_asr.models.ASRModel.from_pretrained("nvidia/parakeet-tdt-0.6b-v2")
output = asr_model.transcribe(['audio.wav'], timestamps=True)
```

**Hugging Face:** https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2

---

### 3. 🥉 **Distil-Whisper** (Best Drop-in Replacement)

| Spec | Value |
|------|-------|
| **Parameters** | 166M (small) / 756M (medium) / 756M (large-v2) |
| **Model Size** | ~650 MB (small) / ~3 GB (large-v2) |
| **Speed** | **6x faster** than Whisper |
| **WER** | Within 1% of Whisper |
| **Developer** | Hugging Face |
| **Released** | 2024 |

**Pros:**
- **6x faster** than original Whisper
- **49% smaller** model size
- Drop-in replacement (same outputs)
- Native Transformers integration
- Supports speculative decoding with Whisper
- Chunked long-form (9x faster for long audio)

**Cons:**
- English only
- Still larger than Moonshine

**Variants:**
- `distil-small.en` - 166M params, fastest
- `distil-medium.en` - 394M params, balanced
- `distil-large-v2` - 756M params, most accurate

**Usage:**
```python
from transformers import pipeline

pipe = pipeline(
    "automatic-speech-recognition",
    model="distil-whisper/distil-small.en",
    chunk_length_s=15,
    batch_size=16,
)
result = pipe("audio.mp3")
```

**Hugging Face:** https://huggingface.co/distil-whisper

---

### 4. **OpenAI Whisper Large-v3-Turbo**

| Spec | Value |
|------|-------|
| **Parameters** | ~809M (but 4 decoder layers vs 32) |
| **Model Size** | ~3.2 GB |
| **Speed** | Much faster than large-v3 |
| **WER** | Slightly worse than large-v3, better than medium |
| **Developer** | OpenAI |
| **Released** | 2024 |

**Pros:**
- Faster than large-v3 with minimal quality loss
- OpenAI official model
- Good multilingual support
- Great accuracy

**Cons:**
- Still large for CPU-only systems
- Slower than distilled models

---

### 5. **ONNX-Optimized Whisper** (For Maximum Speed)

Several community ONNX conversions for CPU inference:

| Model | Size | Use Case |
|-------|------|----------|
| `onnx-community/whisper-tiny-ONNX` | ~150 MB | Ultra-fast CPU |
| `onnx-community/whisper-base-ONNX` | ~290 MB | Balanced CPU |
| `khmyznikov/whisper-int8-cpu-ort` | INT8 quantized | Edge devices |

**Pros:**
- 2-5x faster than PyTorch on CPU
- Lower memory usage
- Can use ONNX Runtime optimizations

**Cons:**
- Manual conversion/setup
- Community maintained

---

## Comparison Table

| Model | Params | Size | Speed | WER | CPU | Best For |
|-------|--------|------|-------|-----|-----|----------|
| **Moonshine Tiny** | 27M | 110MB | ⭐⭐⭐⭐⭐ | Good | ✅ | Live/real-time |
| **Distil-Small** | 166M | 650MB | ⭐⭐⭐⭐⭐ | Very Good | ✅ | Fast + accurate |
| **Distil-Medium** | 394M | 1.5GB | ⭐⭐⭐⭐ | Excellent | ✅ | Best balance |
| **Whisper Small** | 466M | 1GB | ⭐⭐⭐ | Very Good | ⚠️ | Current baseline |
| **Parakeet TDT** | 600M | 2.4GB | ⭐⭐⭐⭐⭐ | **Best** | ⚠️ | Max accuracy |
| **Whisper Turbo** | 809M | 3.2GB | ⭐⭐⭐ | Excellent | ❌ | GPU systems |
| **Distil-Large** | 756M | 3GB | ⭐⭐⭐⭐ | Excellent | ❌ | Quality priority |

## Recommendations by Use Case

### 🎯 For Note-Taking App (Our Use Case)

**Primary Recommendation: Moonshine Tiny**
- Why: 27M params = extremely fast on CPU
- Perfect for real-time transcription
- Small size = easy to bundle
- Built for edge/live transcription

**Alternative: Distil-Small.en**
- Why: Proven Whisper compatibility
- 6x speedup vs Whisper
- Better accuracy than Moonshine
- Still fast on CPU

**High-Accuracy Option: Parakeet TDT 0.6B**
- Why: Best accuracy available
- Built-in punctuation (great for notes)
- Word-level timestamps
- If users want quality over speed

### By Hardware

| Hardware | Recommendation |
|----------|----------------|
| Low-end CPU (<4 cores) | Moonshine Tiny |
| Mid-range CPU (4-8 cores) | Distil-Small or Distil-Medium |
| High-end CPU (8+ cores) | Parakeet TDT |
| GPU available | Parakeet TDT or Whisper Turbo |
| Edge/Raspberry Pi | Moonshine Tiny or ONNX Tiny |

## Implementation Notes

### Moonshine Integration

```python
from transformers import MoonshineForConditionalGeneration, AutoProcessor
import torch

class MoonshineTranscriptionEngine:
    def __init__(self, model_id="UsefulSensors/moonshine-tiny"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = MoonshineForConditionalGeneration.from_pretrained(model_id).to(self.device)
        self.processor = AutoProcessor.from_pretrained(model_id)
    
    def transcribe(self, audio_array, sample_rate=16000):
        inputs = self.processor(audio_array, return_tensors="pt", sampling_rate=sample_rate)
        inputs = inputs.to(self.device)
        
        # Prevent hallucination loops
        token_limit_factor = 6.5 / self.processor.feature_extractor.sampling_rate
        seq_lens = inputs.attention_mask.sum(dim=-1)
        max_length = int((seq_lens * token_limit_factor).max().item())
        
        generated_ids = self.model.generate(**inputs, max_length=max_length)
        return self.processor.decode(generated_ids[0], skip_special_tokens=True)
```

### Distil-Whisper Integration

Replace faster-whisper with:

```python
from transformers import pipeline

distil_pipe = pipeline(
    "automatic-speech-recognition",
    model="distil-whisper/distil-small.en",
    chunk_length_s=15,  # Optimal for Distil-Whisper
    stride_length_s=3,  # Overlap
    batch_size=4,
    device="cpu",
)
```

## Migration Path

### Phase 1: Drop-in Replacement
Replace faster-whisper with **Distil-Medium**:
- Minimal code changes
- 6x speed improvement
- Similar accuracy

### Phase 2: Optimization  
Add **Moonshine Tiny** option:
- For users who want maximum speed
- Toggle in settings
- 17x smaller, much faster

### Phase 3: Accuracy Tier
Add **Parakeet TDT**:
- For users who want best quality
- Optional download (larger)
- Best punctuation/timestamps

## Conclusion

For a note-taking app where users want:
- **Real-time transcription** → Moonshine Tiny (27M)
- **Best balance** → Distil-Medium (6x faster)
- **Maximum accuracy** → Parakeet TDT 0.6B (SOTA)

**My recommendation:** Start with Distil-Medium as default (easy migration), offer Moonshine as "fast mode" option, and Parakeet as "quality mode".

## References

- Moonshine Paper: https://arxiv.org/abs/2410.15608
- Moonshine HF: https://huggingface.co/UsefulSensors/moonshine-tiny
- Distil-Whisper: https://huggingface.co/distil-whisper
- Parakeet TDT: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2
- HF ASR Leaderboard: https://huggingface.co/spaces/hf-asr-leaderboard/leaderboard
