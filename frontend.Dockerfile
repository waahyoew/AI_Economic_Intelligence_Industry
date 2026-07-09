FROM node:20-alpine

WORKDIR /app

# Salin package.json dan package-lock.json dari folder context (frontend)
COPY package*.json ./

# Install dependencies
RUN npm install

# Expose port untuk Vite
EXPOSE 5173

# Jalankan server development Vite
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
