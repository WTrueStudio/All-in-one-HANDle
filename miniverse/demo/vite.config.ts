import { execFile } from 'node:child_process';
import { readdir } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { defineConfig, type Plugin } from 'vite';

const run = promisify(execFile);
const repo = fileURLToPath(new URL('../../', import.meta.url));
const plans = join(repo, 'miniverse', 'planes');

function casinoPlans(): Plugin {
  return {
    name: 'casino-plans',
    configureServer(server) {
      server.middlewares.use('/api/planes', async (request, response) => {
        response.setHeader('Content-Type', 'application/json; charset=utf-8');
        response.setHeader('Cache-Control', 'no-store');
        const fail = (status: number, error: string) => {
          response.statusCode = status;
          response.end(JSON.stringify({ error }));
        };
        if (request.method !== 'GET') {
          response.setHeader('Allow', 'GET');
          fail(405, 'Solo se permite consultar los planes.');
          return;
        }

        try {
          const entries = await readdir(plans, { withFileTypes: true });
          const files = entries.filter(entry => entry.isFile() && /\.json$/i.test(entry.name))
            .map(entry => entry.name).sort((a, b) => a.localeCompare(b, 'es', { numeric: true }));
          const name = new URL(request.url ?? '/', 'http://localhost').searchParams.get('archivo');
          if (name === null) {
            response.end(JSON.stringify(files));
            return;
          }
          if (!files.includes(name)) {
            fail(404, 'El plan ya no está en la carpeta miniverse/planes.');
            return;
          }

          const args = ['-B', '-m', 'backend.miniverse_routes', join(plans, name), '--stdout'];
          const options = { cwd: repo, timeout: 30_000, maxBuffer: 16 * 1024 * 1024,
            env: { ...process.env, PYTHONIOENCODING: 'utf-8' } };
          const result = await run('python', args, options).catch(error => {
            if (process.platform !== 'win32' || (error.code !== 'ENOENT' && error.code !== 9009)) throw error;
            return run('py', ['-3', ...args], options);
          });
          response.end(result.stdout);
        } catch (error) {
          const stderr = (error as { stderr?: string }).stderr?.trim();
          if (stderr?.startsWith('Error: ')) fail(422, stderr.slice(7));
          else {
            server.config.logger.error(String(error));
            fail(500, 'No se pudo leer o convertir el plan. Comprueba el servidor de Miniverse.');
          }
        }
      });
    },
  };
}

export default defineConfig({
  plugins: [casinoPlans()],
  server: {
    port: 3000,
  },
});
