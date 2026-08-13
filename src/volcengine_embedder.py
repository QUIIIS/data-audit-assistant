import requests
import base64
import yaml
from typing import List, Dict, Union, Optional
from pathlib import Path

class VolcengineEmbedding:
    def __init__(self, config_path: str = "config/volcengine_config.yaml"):
        self.config = self._load_config(config_path)
        self.api_key = self.config["volcengine"]["api_key"]
        self.base_url = self.config["volcengine"]["base_url"]
        self.model_id = self.config["models"]["embedding"]["model_id"]
        self.dimensions = self.config["models"]["embedding"].get("dimensions", 1024)
        self.session = requests.Session()
    
    def _load_config(self, config_path: str) -> Dict:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    
    def _get_headers(self) -> Dict:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
    
    def embed_text(self, text: str) -> List[float]:
        url = f"{self.base_url}/embeddings/multimodal"
        payload = {
            "model": self.model_id,
            "input": [{"type": "text", "text": text}],
            "dimensions": self.dimensions,
            "encoding_format": "float"
        }
        response = self.session.post(url, json=payload, headers=self._get_headers(), timeout=30)
        result = response.json()
        if "data" in result and "embedding" in result["data"]:
            return result["data"]["embedding"]
        else:
            raise Exception(f"Embedding failed: {result}")
    
    def embed_image(self, image_path: str) -> List[float]:
        image_base64 = self._image_to_base64(image_path)
        url = f"{self.base_url}/embeddings/multimodal"
        payload = {
            "model": self.model_id,
            "input": [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}],
            "dimensions": self.dimensions,
            "encoding_format": "float"
        }
        response = self.session.post(url, json=payload, headers=self._get_headers(), timeout=30)
        result = response.json()
        if "data" in result and "embedding" in result["data"]:
            return result["data"]["embedding"]
        else:
            raise Exception(f"Image embedding failed: {result}")
    
    def embed_multimodal(self, text: str = None, image_path: str = None) -> List[float]:
        input_list = []
        if text:
            input_list.append({"type": "text", "text": text})
        if image_path:
            image_base64 = self._image_to_base64(image_path)
            input_list.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}})
        if not input_list:
            raise ValueError("At least one of text or image_path must be provided")
        url = f"{self.base_url}/embeddings/multimodal"
        payload = {"model": self.model_id, "input": input_list, "dimensions": self.dimensions, "encoding_format": "float"}
        response = self.session.post(url, json=payload, headers=self._get_headers(), timeout=60)
        result = response.json()
        if "data" in result and "embedding" in result["data"]:
            return result["data"]["embedding"]
        else:
            raise Exception(f"Multimodal embedding failed: {result}")
    
    def embed_batch_text(self, texts: List[str]) -> List[List[float]]:
        vectors = []
        for text in texts:
            try:
                vec = self.embed_text(text)
                vectors.append(vec)
            except Exception as e:
                print(f"Failed to embed: {e}")
                vectors.append([0.0] * self.dimensions)
        return vectors
    
    def _image_to_base64(self, image_path: str) -> str:
        from PIL import Image
        import io
        
        img = Image.open(image_path)
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=85)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")
    
    def get_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a ** 2 for a in vec1) ** 0.5
        norm2 = sum(b ** 2 for b in vec2) ** 0.5
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot_product / (norm1 * norm2)

def create_embedding_client():
    return VolcengineEmbedding()
