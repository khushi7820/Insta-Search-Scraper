import easyocr

reader = easyocr.Reader(
    ['en'],
    gpu=False
)


def extract_username(image_path):

    try:

        results = reader.readtext(
            image_path,
            detail=0
        )

        print("\nOCR TEXT:")
        print(results)

        for text in results:
            print(text)

        return "done"

    except Exception as e:

        print(
            f"OCR Error: {e}"
        )

        return "unknown"