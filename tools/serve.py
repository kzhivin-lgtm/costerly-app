"""Server entry point shared by QA and the container. Keep models in this interpreter."""


def main():
    from agents.detection_coordinate_ocr import start_warmup

    start_warmup()
    from streamlit.web.cli import main as streamlit

    streamlit(prog_name="streamlit")


if __name__ == "__main__":
    main()
