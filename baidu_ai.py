"""
百度AI开放平台 — 图像识别封装
支持 Access Token 自动获取与缓存（有效期30天）
"""
import time
import base64
import json
import requests
from config import config


class BaiduImageRecognizer:
    """百度AI图像识别器"""

    TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
    API_URL = "https://aip.baidubce.com/rest/2.0/image-classify/v2/advanced_general"

    def __init__(self):
        self.api_key = config.BAIDU_API_KEY
        self.secret_key = config.BAIDU_SECRET_KEY
        self._access_token = None
        self._token_expires_at = 0

    def _get_access_token(self):
        """获取或刷新 Access Token（缓存29天自动刷新）"""
        if self._access_token and time.time() < self._token_expires_at:
            return self._access_token

        resp = requests.get(
            self.TOKEN_URL,
            params={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.secret_key,
            },
            timeout=10,
        )
        data = resp.json()
        if "access_token" in data:
            self._access_token = data["access_token"]
            # 有效期30天，提前1天刷新
            self._token_expires_at = time.time() + 29 * 24 * 3600
            return self._access_token
        else:
            raise Exception(f"获取Access Token失败: {data}")

    def classify_image(self, image_path=None, image_url=None):
        """
        通用物体识别 — 高精度版 (advanced_general)

        参数:
            image_path: 本地图片路径 (自动Base64编码)
            image_url: 网络图片URL

        返回:
            {
                "result_num": 5,
                "result": [
                    {"keyword": "猫", "score": 0.98, "root": "动物", "baike_info": {...}},
                    ...
                ]
            }
        """
        token = self._get_access_token()
        url = f"{self.API_URL}?access_token={token}"
        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        if image_path:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")
            params = {"image": image_data, "baike_num": 3, "multi_detect": True}
        elif image_url:
            params = {"url": image_url, "baike_num": 3, "multi_detect": True}
        else:
            raise ValueError("必须提供 image_path 或 image_url")

        try:
            resp = requests.post(url, data=params, headers=headers, timeout=30)
            resp.raise_for_status()
            result = resp.json()

            if "error_code" in result:
                raise Exception(f"百度AI错误 [{result['error_code']}]: {result.get('error_msg', '未知错误')}")

            return result
        except requests.exceptions.RequestException as e:
            raise Exception(f"请求百度AI失败: {e}")

    def extract_summary(self, response):
        """
        从识别结果中提取摘要信息
        返回: (top_category, top_score, result_count, items)
        """
        items = response.get("result", [])
        result_count = response.get("result_num", len(items))

        top_category = ""
        top_score = 0.0
        if items:
            top = items[0]
            top_category = top.get("keyword", "")
            top_score = top.get("score", 0.0)

        return top_category, top_score, result_count, items


# 全局单例
recognizer = BaiduImageRecognizer()
