FROM python:3.10-slim
WORKDIR /app
RUN pip install flask fastapi transformers torch scikit-learn pandas matplotlib plotly
COPY . .
CMD ["python", "app.py"]
EXPOSE 5000
