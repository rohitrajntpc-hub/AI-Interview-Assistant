from io import BytesIO

from pypdf import PdfWriter
from pypdf.generic import (DecodedStreamObject, DictionaryObject, NameObject)

from app.services.resumes import MAX_PDF_BYTES, file_path
from test_auth import account, token


def sample_pdf(lines=None):
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    if lines:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        content = "BT /F1 12 Tf 16 TL 20 740 Td " + " T* ".join(f"({line}) Tj" for line in lines) + " ET"
        stream.set_data(content.encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_resume_setup_and_private_storage(client):
    first, *_ = account(client)
    other, *_ = account(client, "Other")
    headers = token(first)
    response = client.post("/resume/upload", headers=headers, files={
        "file": ("Resume.pdf", sample_pdf(["Ada Lovelace", "Skills: Python, SQL", "Education", "Computer Science"]),
                 "application/pdf"),
    })
    assert response.status_code == 201, response.text
    resume = response.json()
    assert resume["source"] == "mock"
    assert resume["details"]["name"] == "Ada Lovelace"
    assert resume["details"]["skills"] == ["Python", "SQL"]
    path = file_path(first.json()["user"]["id"], resume["id"])
    assert path.is_file()
    assert client.get("/resume", headers=token(other)).json() == []
    assert client.delete("/resume/" + resume["id"], headers=token(other)).status_code == 404
    setup = {"role": "Python", "level": "Entry", "difficulty": "Medium", "duration": 15, "resume_id": resume["id"]}
    assert client.post("/interviews/create", headers=token(other), json=setup).status_code == 404
    interview = client.post("/interviews/create", headers=headers, json=setup)
    assert interview.status_code == 201, interview.text
    assert interview.json()["resume_id"] == resume["id"]
    assert client.delete("/resume/" + resume["id"], headers=headers).status_code == 204
    assert not path.exists()
    assert client.get("/interviews/" + interview.json()["id"], headers=headers).json()["resume_id"] is None


def test_resume_input_validation_and_account_cleanup(client):
    user, *_ = account(client)
    headers = token(user)
    samples = [
        (("resume.pdf", b"fake", "application/pdf"), 415),
        (("resume.pdf", b"%PDF-" + b" " * MAX_PDF_BYTES, "application/pdf"), 413),
        (("resume.pdf", sample_pdf(), "application/pdf"), 422),
        (("resume.pdf", sample_pdf(["Python"]), "text/plain"), 415),
    ]
    for sample, code in samples:
        assert client.post("/resume/upload", headers=headers, files={"file": sample}).status_code == code
    row = client.post("/resume/upload", headers=headers, files={
        "file": ("resume.pdf", sample_pdf(["Projects: A calculator"]), "application/pdf"),
    }).json()
    path = file_path(user.json()["user"]["id"], row["id"])
    assert path.exists()
    assert client.request("DELETE", "/auth/me", headers=headers, json={"password": "long-test-password"}).status_code == 204
    assert not path.exists()
