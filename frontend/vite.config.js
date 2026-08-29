import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
const gateway='http://127.0.0.1:4173';
export default defineConfig({
  plugins:[react()],
  server:{
    port:5500,
    strictPort:true,
    proxy:{
      '/api':{target:gateway,changeOrigin:false},
      '/health':{target:gateway,changeOrigin:false},
      '/public':{target:gateway,changeOrigin:false},
      '/media':{target:gateway,changeOrigin:false}
    }
  },
  build:{sourcemap:false}
});
