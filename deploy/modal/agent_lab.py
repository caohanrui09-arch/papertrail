"""Modal deployment for the Agent lab (GPU, token-gated).

The 10k catalog and the 1.5B weights are NOT in the repo; they live on a private
Modal Volume mounted at /assets and are symlinked into /app at start.
"""
import modal

APP_NAME = 'papertrail-agent-lab'
VOLUME_NAME = 'papertrail-lab'
SECRET_NAME = 'papertrail-lab-token'

app = modal.App(APP_NAME)

image = (
    modal.Image.debian_slim(python_version='3.12')
    .pip_install('torch==2.5.1', index_url='https://download.pytorch.org/whl/cu124')
    .pip_install(
        'transformers==4.57.1', 'tokenizers', 'safetensors', 'huggingface-hub',
        'fastapi', 'uvicorn', 'pydantic>=2', 'numpy', 'scipy', 'scikit-learn',
        'joblib', 'threadpoolctl', 'filelock', 'lm-format-enforcer', 'requests', 'lxml',
    )
    .add_local_dir('.', remote_path='/app',
                   ignore=['data', 'reports', '.cache', '.git', 'runs', 'web', 'node_modules'])
)

assets = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)


@app.function(
    image=image,
    gpu='T4',
    volumes={'/assets': assets},
    secrets=[modal.Secret.from_name(SECRET_NAME)],
    timeout=3600,
    scaledown_window=600,
)
@modal.web_server(port=8802, startup_timeout=900)
def serve() -> None:
    import os
    import pathlib
    import subprocess
    import sys

    for name in ('.cache', 'data', 'reports'):
        target = pathlib.Path('/assets') / name
        link = pathlib.Path('/app') / name
        if target.exists() and not link.exists():
            link.symlink_to(target)

    env = dict(os.environ)
    env.update({
        'PORT': '8802',
        'PAPERTRAIL_BIND': '0.0.0.0',
        'PAPERTRAIL_DATA_DIR': '/assets/visitor',
        'PAPERTRAIL_WORKER_PYTHON': sys.executable,
    })
    subprocess.Popen([sys.executable, '-u', '-m', 'research77.server'], cwd='/app', env=env)
