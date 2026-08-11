# Use an official Node runtime as a parent image
FROM node:20-alpine

# Set the working directory in the container
WORKDIR /app

# Copy package.json and package-lock.json
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy the rest of your frontend application code
COPY . .

# Expose the port Vite runs on
EXPOSE 5173

# Command to run the Vite development server
# The --host flag is REQUIRED for Vite to be accessible outside the Docker container
CMD ["npm", "run", "dev", "--", "--host"]