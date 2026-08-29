import {resolvePermission} from "./permissionResolver.js";

export const TOKEN_KEY="smegrow_token";
export function getToken(){return localStorage.getItem(TOKEN_KEY)||"";}
export function setToken(token){token?localStorage.setItem(TOKEN_KEY,token):localStorage.removeItem(TOKEN_KEY);}

export async function apiFetch(path,options={}){
  const {permission:explicitPermission,skipPermission=false,token:tokenOverride,...fetchOptions}=options;
  const method=String(fetchOptions.method||"GET").toUpperCase();
  const token=tokenOverride??getToken();
  const isForm=typeof FormData!=="undefined" && fetchOptions.body instanceof FormData;
  const headers={Accept:"application/json",...(fetchOptions.headers||{})};

  if(fetchOptions.body!==undefined && !isForm && !headers["Content-Type"]){
    headers["Content-Type"]="application/json";
  }
  if(token)headers.Authorization=`Bearer ${token}`;

  const permission=skipPermission?null:(explicitPermission||resolvePermission(path,method));
  if(token&&permission)headers.Permission=permission;

  const url=path.startsWith("/api/")?path:`/api${path.startsWith("/")?path:`/${path}`}`;
  const response=await fetch(url,{...fetchOptions,method,headers});
  const text=await response.text();
  let body={};
  try{body=text?JSON.parse(text):{};}catch{body={message:text};}

  if(!response.ok||body?.success===false){
    const detail=body?.detail;
    const message=typeof detail==="string"?detail:(detail?.message||body?.message||body?.error||`Request failed (${response.status})`);
    const error=new Error(String(message));
    error.status=response.status;
    error.payload=body;
    throw error;
  }

  return body?.data??body;
}
