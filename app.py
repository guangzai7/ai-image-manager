"""
百度AI图片管理系统 — Flask 主应用
"""
import os
import uuid
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, jsonify

from config import config
from models import init_db, add_image, get_all_images, get_image, delete_image, update_image_description
from models import add_analysis_result, get_analysis_results, get_latest_analysis
from baidu_ai import recognizer

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH


def allowed_file(filename):
    """检查文件扩展名是否合法"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in config.ALLOWED_EXTENSIONS


def get_file_size_str(size_bytes):
    """文件大小转可读格式"""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


# ── 注册模板 Filter ──
app.jinja_env.filters["filesize"] = get_file_size_str


# ── 首页 — 图片列表 ──
@app.route("/")
def index():
    page = request.args.get("page", 1, type=int)
    search = request.args.get("search", "", type=str)
    images, total = get_all_images(page=page, search=search)
    per_page = 20
    total_pages = max(1, (total + per_page - 1) // per_page)

    # 为每张图片附加最新分析结果
    for img in images:
        analysis = get_latest_analysis(img["id"])
        img["analysis"] = analysis

    return render_template(
        "index.html",
        images=images,
        page=page,
        total_pages=total_pages,
        total=total,
        search=search,
    )


# ── 上传页面 ──
@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "POST":
        if "image" not in request.files:
            flash("请选择要上传的图片", "warning")
            return redirect(request.url)

        file = request.files["image"]
        if file.filename == "":
            flash("请选择要上传的图片", "warning")
            return redirect(request.url)

        if not allowed_file(file.filename):
            flash("不支持的文件格式，支持: jpg, png, gif, webp, bmp", "danger")
            return redirect(request.url)

        # 保存文件
        ext = file.filename.rsplit(".", 1)[1].lower()
        stored_name = f"{uuid.uuid4().hex}.{ext}"
        file_path = os.path.join(config.UPLOAD_FOLDER, stored_name)
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        file.save(file_path)

        description = request.form.get("description", "")

        # 存入数据库
        image_id = add_image(
            filename=file.filename,
            stored_name=stored_name,
            file_path=file_path,
            file_size=file_size,
            description=description,
        )

        # 自动调用百度AI识别
        flash_message = "图片上传成功"
        flash_type = "success"
        try:
            result = recognizer.classify_image(image_path=file_path)
            top_category, top_score, result_count, items = recognizer.extract_summary(result)
            add_analysis_result(
                image_id=image_id,
                api_type="advanced_general",
                raw_response=json.dumps(result, ensure_ascii=False),
                top_category=top_category,
                top_score=top_score,
                result_count=result_count,
            )
            if top_category:
                flash_message += f"！识别到: {top_category}，置信度 {top_score:.1%}"
            else:
                flash_message += "，但未识别到明确物体"
        except Exception as e:
            flash_message += f"，但AI识别失败: {str(e)}"
            flash_type = "warning"

        flash(flash_message, flash_type)
        return redirect(url_for("detail", image_id=image_id))

    return render_template("upload.html")


# ── 图片详情页 ──
@app.route("/detail/<int:image_id>")
def detail(image_id):
    image = get_image(image_id)
    if not image:
        flash("图片不存在", "danger")
        return redirect(url_for("index"))

    analyses = get_analysis_results(image_id)
    # 解析 JSON 响应
    for a in analyses:
        try:
            a["parsed"] = json.loads(a["raw_response"])
        except (json.JSONDecodeError, TypeError):
            a["parsed"] = None

    return render_template("detail.html", image=image, analyses=analyses)


# ── 查看上传的图片文件 ──
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(config.UPLOAD_FOLDER, filename)


# ── 重新识别 ──
@app.route("/analyze/<int:image_id>", methods=["POST"])
def analyze(image_id):
    image = get_image(image_id)
    if not image:
        flash("图片不存在", "danger")
        return redirect(url_for("index"))

    try:
        result = recognizer.classify_image(image_path=image["file_path"])
        top_category, top_score, result_count, items = recognizer.extract_summary(result)
        add_analysis_result(
            image_id=image_id,
            api_type="advanced_general",
            raw_response=json.dumps(result, ensure_ascii=False),
            top_category=top_category,
            top_score=top_score,
            result_count=result_count,
        )
        if top_category:
            flash(f"重新识别成功！主要识别: {top_category} (置信度 {top_score:.1%})", "success")
        else:
            flash("识别完成，但未检测到明确物体", "info")
    except Exception as e:
        flash(f"识别失败: {str(e)}", "danger")

    return redirect(url_for("detail", image_id=image_id))


# ── 更新备注 ──
@app.route("/detail/<int:image_id>/note", methods=["POST"])
def update_note(image_id):
    description = request.form.get("description", "")
    update_image_description(image_id, description)
    flash("备注已更新", "success")
    return redirect(url_for("detail", image_id=image_id))


# ── 删除图片 ──
@app.route("/delete/<int:image_id>", methods=["POST"])
def delete_image_route(image_id):
    image = get_image(image_id)
    if image:
        # 删除物理文件
        try:
            os.remove(image["file_path"])
        except FileNotFoundError:
            pass
        # 删除数据库记录
        delete_image(image_id)
        flash(f"已删除: {image['filename']}", "info")
    return redirect(url_for("index"))


# ── API: 识别结果 JSON ──
@app.route("/api/analysis/<int:image_id>")
def api_analysis(image_id):
    analyses = get_analysis_results(image_id)
    for a in analyses:
        try:
            a["parsed"] = json.loads(a["raw_response"])
        except (json.JSONDecodeError, TypeError):
            a["parsed"] = None
    return jsonify(analyses)


if __name__ == "__main__":
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    init_db()
    print(f"""
╔══════════════════════════════════════════╗
║      百度AI图片管理系统 v1.0              ║
║      http://localhost:5000               ║
╚══════════════════════════════════════════╝
    """)
    app.run(debug=True, host="0.0.0.0", port=5000)
