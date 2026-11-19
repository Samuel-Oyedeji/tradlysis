// Prisma CLI configuration. Prisma is used only for the schema and migrations;
// the Python engine talks to the database through SQLAlchemy (see app/db/models.py).
import "dotenv/config";
import { defineConfig, env } from "prisma/config";

export default defineConfig({
  schema: "prisma/schema.prisma",
  migrations: {
    path: "prisma/migrations",
  },
  datasource: {
    // DIRECT_URL (optional): a session-pooler or direct URL for migrations, when DATABASE_URL
    // points at Supabase's transaction pooler (port 6543), which Prisma migrations cannot use.
    url: process.env.DIRECT_URL || env("DATABASE_URL"),
  },
});
