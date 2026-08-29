import 'dotenv/config';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import express from 'express';
import compression from 'compression';
import helmet from 'helmet';
import {createProxyMiddleware} from 'http-proxy-middleware';

const __dirname=path.dirname(fileURLToPath(import.meta.url));
const ROOT=path.resolve(__dirname,'..');
const DIST=path.join(ROOT,'dist');
const PORT=Number(process.env.PORT||4173);
const BACKEND_ORIGIN=(process.env.BACKEND_ORIGIN||'http://127.0.0.1:8000').replace(/\/$/,'');
const GATEWAY_ONLY=process.argv.includes('--gateway-only');
const app=express();
app.disable('x-powered-by');
app.set('trust proxy',1);
app.use(helmet({contentSecurityPolicy:{directives:{defaultSrc:["'self'"],scriptSrc:["'self'","'unsafe-inline'"],scriptSrcAttr:["'unsafe-inline'"],styleSrc:["'self'","'unsafe-inline'"],imgSrc:["'self'",'data:','blob:'],connectSrc:["'self'"],frameSrc:["'self'"],fontSrc:["'self'",'data:'],objectSrc:["'none'"],frameAncestors:["'none'"]}},crossOriginResourcePolicy:{policy:'same-site'}}));
app.use(compression());

app.get('/health',async(_req,res)=>{try{const r=await fetch(`${BACKEND_ORIGIN}/health`);res.status(r.ok?200:503).json({ok:r.ok});}catch{res.status(503).json({ok:false});}});

// Protected API. The browser sends only the bearer session token plus the Permission
// intent header. The proxy forwards both unchanged; it never accepts user/business IDs
// as authorization headers.
app.use('/api',createProxyMiddleware({
  target:BACKEND_ORIGIN,
  changeOrigin:false,
  pathRewrite:(path)=>`/api${path}`,
  on:{proxyReq:(proxyReq,req)=>{
    const auth=req.headers.authorization;
    const permission=req.headers.permission;
    if(auth) proxyReq.setHeader('Authorization',auth); else proxyReq.removeHeader('authorization');
    if(permission) proxyReq.setHeader('Permission',permission); else proxyReq.removeHeader('permission');
    proxyReq.removeHeader('x-user-id');
    proxyReq.removeHeader('x-business-user-id');
    proxyReq.removeHeader('x-business-id');
    proxyReq.removeHeader('x-role');
  }}
}));

app.use('/public',createProxyMiddleware({target:BACKEND_ORIGIN,changeOrigin:false,pathRewrite:(path)=>`/public${path}`}));
app.use('/media',createProxyMiddleware({target:BACKEND_ORIGIN,changeOrigin:false,pathRewrite:(path)=>`/media${path}`}));

if(!GATEWAY_ONLY){
  app.use(express.static(DIST,{index:false,maxAge:process.env.NODE_ENV==='production'?'1d':0}));
  app.get('*',(_req,res)=>res.sendFile(path.join(DIST,'index.html')));
}
app.listen(PORT,()=>console.log(GATEWAY_ONLY?`SMEGROW API gateway running on http://localhost:${PORT}`:`SMEGROW React + API gateway running on http://localhost:${PORT}`));
