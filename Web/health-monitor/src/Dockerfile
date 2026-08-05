FROM node:20-alpine

WORKDIR /usr/src/app

COPY package*.json ./

RUN npm install --production

COPY . .

ENV GZCTF_FLAG="HIBCHB26{local_flag_testing}"

EXPOSE 3000

CMD [ "node", "app.js" ]
