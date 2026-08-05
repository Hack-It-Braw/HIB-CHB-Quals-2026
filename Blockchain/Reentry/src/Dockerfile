FROM dimasmaualana/eth:latest

ENV LAUNCHER_PORT=5000

COPY deploy/ /home/ctf/
COPY .env /home/ctf/.env

COPY contracts /tmp/contracts

RUN true \
    && cd /home/ctf \
    && pip install -r requirements.txt --break-system-packages \
    && cd /tmp \
    && forge build --root /tmp --contracts /tmp/contracts --out /home/ctf/compiled \
    && rm -rf /tmp/contracts \
    && true
