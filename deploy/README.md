# Host Planwright

GitHub builds and the server pulls. Pushing to `main` runs the checks, then builds `ghcr.io/abishek-0412/planwright:sha-<commit>`. You release when you choose, with one command on the server.

The home page is public. Everything else needs the password in `app.env`, entered on the sign-in page; there is no user name. Changing it signs everyone out. There is one shared password and no separate accounts, so everyone who has it sees the same projects.

## Once, on the server

```bash
mkdir -p /data/workspace/planwright && cd /data/workspace/planwright
# copy compose.yml, deploy.sh and app.env.example from this folder here

# a GitHub token with only read:packages, so the server can pull the image
docker login ghcr.io -u Abishek-0412

cp app.env.example app.env && chmod 600 app.env
instabox-port publish 8010        # prints the public address: put its name in app.env
./deploy.sh sha-<commit>          # the tag is in the GitHub Actions run summary
```

## Every release

```bash
./deploy.sh sha-<commit>
```

It checks the settings and backs up the database to `/data/backups/planwright` before it changes anything, and keeps the newest 30 backups. Projects are in `./data` and search vectors in `./qdrant`; no release deletes either. Vectors are not backed up because Planwright makes them again. To go back, run `./deploy.sh $(cat .previous-version)`.

## Look inside the vector database

Qdrant accepts connections from the server only and needs the key in `app.env`. From your computer:

```bash
ssh -p 2222 -L 6333:127.0.0.1:6333 <your InstaBox address>   # then open http://localhost:6333/dashboard
```

## Differences from your own computer

- **Code folder:** the server can only read folders inside its container, so connecting a code folder needs a copy running on your computer.
- **Models:** documents are sent to OpenRouter and the chosen model's provider.
