# The Doppelganger backend as one package for the live server (a Hugging Face Docker Space on free
# "CPU basic" hardware). The host builds it from this recipe; nothing gets installed on your PC.
# Inside: Python 3.12, CPU-only PyTorch, the official Linux Stockfish 19 (checked by its fingerprint)
# and the two Maia-2 model files, all built in, so nothing is downloaded while people play.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Stockfish 19 from the official GitHub release (GPL-3: it runs on the server only). The build stops if
# the download's SHA-256 fingerprint isn't the published one, or if the engine doesn't answer.
ARG STOCKFISH_URL=https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz
ARG STOCKFISH_SHA256=9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f
RUN python -c "import hashlib, sys, urllib.request; \
data = urllib.request.urlopen(sys.argv[1], timeout=300).read(); \
digest = hashlib.sha256(data).hexdigest(); \
assert digest == sys.argv[2], 'Stockfish download has the wrong fingerprint: ' + digest; \
open('/tmp/stockfish.tar.gz', 'wb').write(data)" "$STOCKFISH_URL" "$STOCKFISH_SHA256" \
 && mkdir /tmp/stockfish && tar -xzf /tmp/stockfish.tar.gz -C /tmp/stockfish \
 && find /tmp/stockfish -type f -name 'stockfish-linux-x86-64-universal' -exec install -m 755 {} /usr/local/bin/stockfish \; \
 && rm -rf /tmp/stockfish /tmp/stockfish.tar.gz \
 && printf 'uci\nquit\n' | /usr/local/bin/stockfish | grep -q uciok
ENV STOCKFISH_PATH=/usr/local/bin/stockfish

# Python packages. PyTorch comes from its CPU-only index first (the normal one would add ~3 GB of GPU files
# this server can't use); the rest then finds torch 2.8.0 already installed.
COPY requirements.txt /tmp/requirements.txt
RUN pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r /tmp/requirements.txt

# Hugging Face runs the container as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH
RUN mkdir -p /home/user/app/models/maia2 /home/user/app/cache
WORKDIR /home/user/app

# The two Maia-2 model files (MIT, ~280 MB each), checked against maia2's SHA-256 fingerprints. This comes
# before the app code, so a code change doesn't download them again.
RUN python -c "from maia2 import model; \
[model.from_pretrained(type=kind, device='cpu', save_root='models/maia2') for kind in ('blitz', 'rapid')]"

COPY --chown=user . /home/user/app

EXPOSE 7860
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
