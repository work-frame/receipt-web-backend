import os
import io
import base64
import fitz
import tempfile
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from extractor import extract_receipt_data, extract_from_image
from excel_writer import write_receipt_to_buffer

load_dotenv()

app = FastAPI()

# Allow React frontend to talk to this server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def get_extension(filename):
    return os.path.splitext(filename)[1].lower()


@app.get("/")
def root():
    return {"status": "Receipt processor is running"}


@app.post("/extract")
async def extract(file: UploadFile = File(...)):
    ext = get_extension(file.filename)

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, JPG, JPEG and PNG files are supported"
        )

    contents = await file.read()

    try:
        if ext == ".pdf":
            # Read text from PDF
            doc = fitz.open(stream=contents, filetype="pdf")
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()

            if not text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Could not extract text from PDF"
                )

            data = extract_receipt_data(text)

        else:
            # Send image directly to Groq vision
            image_base64 = base64.b64encode(contents).decode("utf-8")
            media_type = (
                "image/png" if ext == ".png" else "image/jpeg"
            )
            data = extract_from_image(image_base64, media_type)

        if not data:
            raise HTTPException(
                status_code=422,
                detail="AI could not extract data from this file"
            )

        return {"success": True, "data": data}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/download")
async def download(file: UploadFile = File(...)):
    ext = get_extension(file.filename)

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    contents = await file.read()

    try:
        if ext == ".pdf":
            doc = fitz.open(stream=contents, filetype="pdf")
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()
            data = extract_receipt_data(text)
        else:
            image_base64 = base64.b64encode(contents).decode("utf-8")
            media_type = (
                "image/png" if ext == ".png" else "image/jpeg"
            )
            data = extract_from_image(image_base64, media_type)

        if not data:
            raise HTTPException(status_code=422, detail="Extraction failed")

        processed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        excel_buffer = write_receipt_to_buffer(data, processed_at)

        return StreamingResponse(
            excel_buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": "attachment; filename=receipt.xlsx"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))