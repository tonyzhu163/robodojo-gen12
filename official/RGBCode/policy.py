from math import acos,asin as ds,atan2 as F,cos as r,hypot as x,pi as h,sin as t,sqrt as cq,ceil as bU;import numpy as d,cv2 as q;n=lambda a,b:a.append(b);bt=lambda a,b:a.astype(b);o=lambda a,*b:a.max(*b);p=lambda a,*b:a.mean(*b);D=lambda a,*b:a.min(*b);bN=-.002;c=-1;cf=.0005;ad=.001;af=.002;ag=.003;bs=.004;aW=.005;aw=.006;bh=.008;ay=.009;ai=.01;E=.012;ce=.0125;W=.014;aA=.015;aB=.016;aS=.017;aj=.018;ac=.02;aC=.021;an=.022;aD=.024;aE=.025;ao=.026;bz=.033;X=.035;Y=.04;bA=.044;bo=.045;ap=.05;bB=.054;ae=.055;Z=.06;bp=.065;aJ=.08;bq=.085;B=.09;y=.1;bP=.102;ak=.108;aT=.11;aU=.12;br=.125;K=.13;G=.14;aq=.15;bQ=.155;aK=.16;aL=.166;aF=.25;ar=.32;I=.41;v=.45;l=.5;bd=.52;s=.543;at=.55;au=.65;av=.75;aV=.89;al=100;u=12;be=180;bf=640;m=False;b=None;db=StopIteration;i=True;a=abs;bC=q.Canny;dc=q.GaussianBlur;dd=q.absdiff;de=q.approxPolyDP;df=q.boundingRect;cx=q.boxFilter;dg=q.connectedComponents
L=q.contourArea;cy=q.cvtColor;dh=q.distanceTransform;di=q.minAreaRect;dj=q.minEnclosingCircle;dk=q.minMaxLoc;dl=q.morphologyEx;O=enumerate;bD=float;bg=int;f=len;bR=list;e=max;k=min;_=d.arange;bS=d.argmax;j=d.array;dm=d.asarray;dn=d.average;C=d.clip;cz=d.column_stack;do=d.convolve;cg=d.cross;ca=d.diff;by=d.float32;bn=d.hypot;cX=d.linalg;cu=cX.eigh;U=cX.norm;N=d.linspace;cb=d.maximum;ba=d.median;bO=d.minimum;cY=d.moveaxis;cv=d.percentile;cZ=d.polyfit;z=d.ptp;c_=d.quantile;bb=d.roll;cc=d.sign;cw=d.sort;cd=d.subtract;aQ=d.uint8;az=d.where;da=d.zeros_like;S=range;bc=round;V=sorted;aR=sum;am=zip;A=h/2;bi=c,1;ct,b_=6400/22.212,cq(av)
def ab(c,d,e=0):b=(240.-d)/ct;a=(s-e)/(b_-l*b);return(c-320.)*a/ct,(l+b_*b)*a-I
cC,cW=.264,x(.245,.056)
def bm(w,m,n,o,s,g,v=b):
 if not a(s)<=3.14:return
 f,d=cC,cW;l=(f*f+d*d-m*m-n*n)/(2*f*d);i=v is b
 if not a(l)<=1+1e-12*i:return
 j=acos(e(c,k(1,l)));u=h-F(n,m)-F(d*t(j),f-d*(r(j)if i else l));p=j-F(.056,.245);q=u-p;return[w,u,p,q-A+o if i else q-o,0 if i else v,s,g]
def aa(n,f,g,e,o=0,m=1,c=b):
 if n not in bi or not 0<=m<=1:return
 f,g,e=f-.3*n,g+v,e-.1005
 if(a:=f*f+g*g-cf**2)<=0:return
 a=cq(a);i=F(-f,g)+F(cf,a);a-=ac;l,d=cC+cW,.2417
 if c is b:
  c=0
  if x(a,e+d)>l:
   if(j:=x(a,e))>l+d:return
   c=F(e,a)+ds(k(1,(j*j+d**2-l**2)/(2*j*d)))
 if not-h/2<c<A:return
 return bm(i,a-d*t(c),e+d*r(c),c,F(t(i-o),r(i-o)*r(c)),m)
cA=j([[.0]*6+[1.]]*2);aI=cA.copy();aI[:,0]=.8,-.8;aI[:,2]=aT
def ah(d,e,f=0):b,c=s-f,e+I;a=ct/(l*c+b_*b);return 320+d*a,240+(l*b-b_*c)*a
cV=lambda a:a/U(a)
aN=lambda a:j([r(a),t(a)])
T=lambda a:j([-a[1],a[0]])
def M(b):a=aN(b);return a,T(a)
cD=lambda a:[j([*b,0])for b in M(a)]
cK=lambda c,a,d,e:c+d[:,b,b]*a+e[:,b]*T(a)
Q=lambda a,b,c=0:j(ab(a,b,c)).T
bI=lambda a,b,c=0:by(ab(a,b,c)).T
aG=lambda a:k(1,e(G,(a+.011)/ak))
aM=lambda a:F(a[1],a[0])
H=lambda a,b:x(a[0]-b[0],a[1]-b[1])
w=lambda b,a:x(a[0]-.3*b,a[1]+v)
bj=lambda a:k(a,key=lambda c:c[0],default=b)
cL=lambda b,c:V((e(w(a,b),w(a,c)),a)for a in bi)
dL=lambda a,b:cL(a,b)[0][0]
dq=lambda a,b,c:ac-.264*r(a)+.245*r(b-a)-.056*t(b-a)+.2417*r(a-b-c)
cU=lambda a:a[3]-a[1]+a[2]+A
bu=lambda a,b=1:b*a*a*(3-2*a)
bY=lambda a,b=1:bu(N(0,1,a)[1:],b)
ci=lambda a,b,e,c:O(d.r_[N(a,b,e),N(b,a,c)])
cr=lambda a,b,c,d=90:e(c,bU(d*H(a,b)))
def dQ(y,i,v,s,I,H=.24,d=0,q=0):
 b=aG(s);n=k(1,b+(bd if s<aW else H));g=[]
 for J in i,v:
  A,B,C,j=J[:4]
  if d:j+=q
  l=C
  for D in S(3):
   if not(m:=aa(y,A,B,l,j,n)):return
   w=cU(m);x=.01257*r(w)+(bB*n-.007)*a(t(w)*t(m[5]))
   if l>=x+ad:break
   if(l:=x+.0015)>C+aw:return
  else:return
  if not(G:=aa(y,A,B,I,j,n)):return
  g+=(G,m)
 bl,N,o,F=g
 if not d:
  D,q=bj((a(bl[5]+f)+a(o[5]+f),f)for f in(-h,.0,h)if all(a(p[5]+f)<=3.14 for p in g))
  for p in g:p[5]+=q
 if a(bl[5]-o[5])>h+ai:return
 if d:b=k(b,aG(i[4]))
 z=e(d,s)>ae;E=cr(i,v,14,84)if z or d else 14;K,M,L=(9,14,u)if z else(6,9,8);return bW(bl,N,b,u,7,K,M)+bW(o,F,b,8,6,L,E)[::c]
class ec:
 def __init__(d,D):d.j=D;d.f=d.a=cA;d.g=30;d.d=[];d.h=0
 def __call__(d,i,g,h=0):
  if d.f is b or i is b or not h and(i[0]is b or i[1]is b):d.f=b;return
  l=d.f.copy();l[(h+1)//2 if h else...]=i;r=l-d.f;g=e(g,bU(o(a(r[:,:6]))*10));E=_(1,g+1)[:,b,b]/g;d.d.extend(d.f+bu(E)*r);d.f=l
 def c(d,m,h=0):
  for i,g,*q in m:d(i,g,q[0]if q else h)
 def i(d,m=(),h=0,s=b,t=0,C=()):
  d.c(m,h)
  if s is not b:d(s,10);d(d.f,2)
  l,g=d.f,f(d.d);d.c(C);p,d.d=d.d,[]
  if d.f is b or t and d.h+f(p)>t:d.f=d.a;return
  k=j([d.a,*p[:g]]);d.f=d.a=l;d.h+=g
  if(k[:,:,6]<.4).any():bM=k[:,:,:6];bM[1:c]+=ca(bM,2,0)/4
  return k[1:].reshape(c,14).tolist()
 def e(d,m=(),h=0):return d.i(m,h,aI)
 def k(d,k,n,w,x=.075,A=1,z=.24,B=28):
  d.g=B
  if 0<w<.084:
   for F,v in cL(k,n):
    u=dQ(v,k,n,w,e(k[2],n[2])+x,z)
    if u:return d.e([(i,bU(g*A)if 2<=y<=5 else g)for y,(i,g)in O(u)],v)
ax=j([0,I])
cR=lambda a,b:a-(a+ax)*b
def bE(c,*b):
 for a in aZ(c,*b):yield a,*df(a)
def cF(e):
 a,d,f,a=q.connectedComponentsWithStats(aQ(e))
 for c,b in O(f[1:],1):yield d,c,b
cS=lambda b,d,a,e,f,g=0,c=i:cs(b,*ah(*cK(d,a,e,f).transpose(2,0,1),g),c)
def dM(f,e,a):b=d.int32((f*e+a).round());c=q.fillPoly(d.zeros((2*a,)*2,aQ),[b],1);return b,c,dh(c,2,5)
def bV(g,h,f,e,i=-256):d,b,a=cY(bt(g,bg),c,0);return(d>=h)&(b>f)&(d-a>e)&(b-a>i)
def cs(c,a,b,d=i):
 if d:a,b=a.round(),b.round()
 return c[bt(b,bg).clip(0,479),bt(a,bg).clip(0,639)]
bF=lambda a:q.split(cy(a,41))
def aH(a,c=1,e=m):d=2 if e else 3;return dl(aQ(a),d,b,iterations=c)
def aZ(d,c=m,b=m):e=1 if c else 0;a=1 if b else 2;return q.findContours(aQ(d),e,a)[0]
def bH(i,d=-90.):
 g,(f,c),b=di(i)
 if a(d)==1:b=b*h/be+d*h*(d*(c-f)>0)/2
 else:b=(b+d*(f<c))*h/be
 return g,e(f,c),k(f,c),b
def dS(g,f,c):
 for e,d,b in cF(g):
  if f<b[4]<c:a=e==d;yield a,*az(a)
dp,cB=ab(*d.ogrid[:480,:bf][::c])
def R(k):g,l,e=bF(k);f=bt(l,d.uint16)*e<22*255;m,b=dg(aQ(f));h=aH((b>0)&d.isin(b,d.r_[b[c],b[:,0],b[:,c]]),6);j=((g<4)|(g>13)|f)&(a(dp)<.67)&(cB<.47)&(cB>-I)&((h==0)|(e>230));return aH(j,1,i)>0
em=lambda a:dg(aQ(R(a)))[1]
def dN(a,g=m):
 if g:h,e,j,i=650,[360,264],(720,430),.66
 else:a=cy(a,7);h,e,j,i=500,[400,160],(800,500),.85
 f=by([[0,0],[0,480],[bf,0],[bf,480]]);k=bI(*f.T+l*g)*h+by(e);b=q.getPerspectiveTransform(f,k);c=dc(q.warpPerspective(a,b,j),(3,3),i);return c,b,(q.Sobel(c,5,1-d,d)for d in S(2))
def cm(I):
 D,F,H=dN(I);w=q.HoughCircles(D,4,1,u,b,al,av,6,56)
 if w is b:return[]
 t,s=az(bC(D,20,50));z,A=[r[t,s]for r in H];r=bn(z,A)+1;C=[]
 for m,o,g in w[0]:
  c,e=s-m,t-o;y=bn(c,e);E=(a(y-g)<3)&(a(c*z+e*A)>.92*r*y);c,e=c[E],e[E]
  if f(c)<u:continue
  i,l,L=cX.lstsq(j([2*c,2*e,1+c*0]).T,c*c+e*e,b)[0]
  if x(i,l)>4:continue
  m,o,g=m+i,o+l,cq(L+i*i+l*l);c-=i;e-=l;B=a(bn(c,e)-g)<1.5;G=d.arctan2(c[B],e[B]);v=f(d.unique(d.floor(G*u/h)%24))/24;v-=((bn(s-m,t-o)<av*g)&(r>120)).sum()/(16*g)
  if v>=.6:
   (k,p),(K,M)=q.perspectiveTransform(j([[[m,o],[m+g,o]]]),cX.inv(F))[0]
   if 0<=k<bf and 0<=p<480:k,p,g=map(bD,(k,p,K-k));i,l=ab(k,p);n(C,(i,l,ab(k+g,p)[0]-i,bD(v),k,p))
 return V(C,key=lambda J:-J[3])
def bw(d,e=90):
 for c in V(aZ(R(d)),key=L,reverse=i):
  b=q.moments(c);a=b['m00']
  if a>=e:yield b['m10']/a,b['m01']/a,c[:,0]
def cH(i,f=m):
 for l,n,d in bw(i,66 if f else 90):
  c=j(ab(*d.T));g=(D(c,1)+o(c,1))/2;b=z(c,1)/(1+a(g+ax)/s);h=f and L(d)<90
  if aj<D(b)and o(b)<k(.031 if h else ae,D(b)*1.25):e=p(b)+ad;yield*(ab(l,n,.011)if h else cR(g,e/1.086)),e
aO=lambda c,a=2:ba([b[a]for b in c]or[bz])
def aY(x):
 H=aO(cH(x));j,v=[bO(135,o(a(F),2))for F in dN(x,i)[2]];e=da(j);B=e.copy()
 for l in S(8,16):
  r=l*2/650;b=r/(1+r/s);w=a(b-H)
  if w>bh:continue
  k=2*l-4;G=cx(v,c,(k,1)),cx(j,c,(1,k));h=d.stack([bb(J,f*l,E)for E,J in O(G)for f in bi]);C=p(h,0)+.33*D(h,0)-w*2600;m=(C>e)&(cx(j+v,c,(k-2,)*2)<D(h,0));e[m]=C[m];B[m]=b
 u,t=az((e>=95)&(e==q.dilate(e,d.ones((23,23),aQ))));y=[]
 for f,g in am(t,u):
  if 20<f<700 and 30<g<385:b=B[g,f];A=1-b/s;n(y,tuple(map(bD,((f-360)/650*A,((g-264)/650+I)*A-I,b,e[g,f]))))
 z=bv(y,3,i)[1];b=aO(z)+ad;return[(t,u,b)for t,u,r,K in z]
def bv(g,p=3,A=m):
 j=p==5
 if A or f(g)>p:g=V(g,key=lambda c:(c[3],c),reverse=i)
 o,t=99,[]
 for l,l,x,u in g:
  q=[];h=g
  for z in S(p):
   if not h:break
   c=k(h,key=lambda b:a(b[2]/x-1+z*j/6)+(y*a(b[3]-u)if j else-aW*b[3]));n(q,c);h=[b for b in h if H(b,c)>v*(b[2]+c[2])]
  else:
   l,l,r,b=am(*q);s=a(cw(r)/e(r)-(_(2,7)/6 if j else 1));w=aR(s)+(.4*d.std(b)if j else-aW*aR(b))
   if e(s)<br and w<o:o,t=w,V(q,key=g.index)
 return o,t
def dw(t,A=m):
 d=[(j,p,2*v,0)for j,p,v,*w in cm(t)if.046<v<aT]
 if f(d)!=3 or z([b[2]for b in d])>=an:
  i=[]
  for C,D,y in bw(t,bf):
   b=bI(*y.T+l);e=dj(b)[0]+ax;e/=x(*e);r=T(e);u=b@r;c=z(u)
   if B<c<.22:b=*e*(o(b@e)-c/2)+r*aP(u),c,0;g=k(d,key=lambda q:H(q,b)+a(q[2]-c)/2,default=b);n(i,g if H(g,b)<.011 and a(g[2]-c)<aB else b)
  if f(i)>=k(f(d),3):d=i
 for j,p,c,w in d if A else bv(d)[1]:h=1-.31*c/s;yield h*j,h*(p+I)-I,c*h/2
def eg(h):
 b=Q(*h.T+l)+ax;c=(D(b,0)+o(b,0))/2;g=e(y,x(*c));d=c/g;a=z(b@T(d));f=z(b@d)
 if an<a<aL and.84*a<f<3.6*a:return*c,a,(f/a-1)/g
def cI(G):
 d,k,e=bF(G);E=(d>11)&(d<23)&(k>44)&(e>91)&(e<182);F=p(E[155:314,85:555])>aJ
 if F:z,r=2,(d>=19)&(e>be)&(k>110)|(d>24)&(k>90)|(e<76)|(k<57)&(e>193)
 else:z,r=1,(d>=15)|(d>=u)&(e>150)|(e<66)|(k<35)
 r=aH(aH(r|(d<3),z),1,i);g=[]
 for c,C,D,w,v in bE(r,m,i):
  if 9<w<138 and 9<v<130 and L(c)>74 and u<C<628-w and 135<D<383-v:
   j,l=ab(C+w/2,D+v/2)
   if a(j)<.59 and-.36<l<K:n(g,c[:,0])
 yield 0,g
 if f(g)!=4:return
 for x,c in O(g):
  j=c-bb(c,14,0);l=bb(j,-14,0);o=cg(j,l)/cb(y,U(j+l,b,1));o=do(o,[.2,.6,.2],'same');s=[];t=f(c)
  for h in(-o).argsort():
   if o[h]<1.8 or f(s)>=8:break
   if any(H(c[h],c[q])<=7 for q in s):continue
   for q in s:
    B=(q-h)%t
    if 21<B<t-21:A=(_(t)-h)%t<B;yield ad*H(c[h],c[q]),g[:x]+g[x+1:]+[c[A],c[~A]]
   n(s,h)
def dy(o,p=m):
 g=99;d=[]
 for h,n in cI(o):
  c=bR(filter(b,map(eg,n)))
  if p and not h and f(c)<=5:d=c
  else:
   e,c=bv(c,5);e+=h
   if e<g:g,d=e,c
 i=aO(d,3)>1.9
 for q,r,l,s in d:
  a=l/(1+1.3*l)
  if aC<a<K:yield a,*j([q,r])*(1-(1.76 if i else 1.24)*a)-ax,(.77 if i else.93)*a,0,k(.072,au*a)
def dK(a,e=m):d=q.convexHull(a,b,m,m);c=q.convexityDefects(a,cw(d,0)if e else d);return[]if c is b else c[:,0]
def ej(P,Z):
 for x,v,w,ak,s,_,g in(m,aw,aw,-h/4,.38,71,bi),(i,an,bs,A,.46,79,(0,)):
  Y=aZ(R(Z),m,i)
  if not Y or L((X:=e(Y,key=L)))<4000:return
  Z=Q(*X[:,0].T,ag)
  if not x:
   try:C=dK(X)
   except q.error:return
   if f(C)<2:return
   H,y=V(Z[C[C[:,3].argsort()[-2:],2]],key=lambda I:I[0]);C=y-H
   if not G<(M:=U(C))<.38:return
   W=(H+y)/2;C/=M;S=j([C,T(C)])
  D=(Z-W)@S.T;O=[]
  for B in bi:
   I=D[a(D[:,0])<au*M if x else B*D[:,0]>au*M]
   if not f(I):return
   z,Z=p(I[(d:=I@[B,c])>o(d)-aA],0);z-=B*v;Z+=w;y=(z+B*aW,o(D[:,1])-E)if x else(B*M-z,Z);H,y=j([(z,Z),y])@S+W;n(O,(B,H,y-H,aM(C)+B*ak))
  K=0
  def F(v,_=b,J=1,g=.64):
   D=[aa(B,*H+J*s,_ or.0385,w,g)for B,H,s,w in O if B*K>=0]
   if _ or b not in D:P(D[0]if K else D,v,K)
  F(22,bq,0);F(16,ce,0);F(u,ce,0,0);F(5,ce,0,0);y=s*k(U(I[2])for I in O)
  for K in g:
   for Z in N(0,h,_)[1:]:J=l-l*r(Z);F(1,ce+ao*J+y*t(Z),J,0)
   F(2,g=0);F(9)
   for J in(1,aF)if K<0 else(1,):F(u,.105,J)
  Z=yield(P.i if x else P.e)()
def dR(D,H):
 C=ad if H else aB;Z=z(D,2);U=(Z<25)&((O:=o(D,2))>85)&(O<195)if H else R(D)&(Z>25);U&=(a(dp)<.58)&(a(cB)<.37);P=d.mgrid[-40:41,-40:41][::c]*af
 def J(C):return q.remap(aQ(L),*by(j(ah(*F[:,b,b]+P,C))-l),0)
 def I(A,B):return G[A:,B:]-G[:-A,B:]-G[A:,:-B]+G[:-A,:-B]
 for _,V,t,u in(m,.74,135,1700),(i,ao,130,2200):
  W=b
  if _:U=R(D)&((Z<25)==H)
  for L,k,g in dS(U,t,u):
   T=Q(g+l,k+l,C);T=T[cs(L if _ else U,*ah(*T.T),m)]
   if f(T)<al:continue
   F=p(T,0)
   if _:
    X,B,A,e=bH(by(T),1);Y,w=M(e)
    if(F-X)@Y>0:e+=h;Y=-Y
    t,u=(T-X)@Y,(T-X)@w;u=a(B-.082)+a(A-.063)+a(p(t)+.011)+y*p((t>-aA)&(a(u)>E))
    if u<V:V,W=u,j([*X,e])
    continue
   if o(a(T-F))>aT:continue
   K=by(J(C)&J(0))
   if not 310<(N:=K.sum())<1030:continue
   for n in S(0,360,2):
    r=q.getRotationMatrix2D((40,40),n,1);G=q.integral(q.warpAffine(K,r,(81,81)));x,v,x,(g,k)=dk(I(30,10)[:,:-30]+I(10,30)[10:-10,10:]);s=2*v/(N+600)
    if s>V:u=[g-20.5,k-25.5]@r[:,:2];V,W=s,j([*F+af*u,n*h/be])
  if W is not b:return W
def ea(c,d):
 b=d-c;b[2]=(b[2]+h)%(2*h)-h
 if x(*b[:2])>=aw or a(b[2])>=B:return b
def cM(f,m,d,j):
 if(h:=ea(f,m))is b:return
 for t,l in cL(f,f+d*h):
  def c(i,n,s=aA,g=at):q,r,p=f+i*h;return bk(l,q,r,s,g,n,p)
  o=N(0,1,16+bg(d*e(x(*h[:2])*165,a(h[2])*26)));k=[c(0,14,j),c(0,8),*(c(i,1 if i else 7,aA,aG(W))for i in bu(o,d)),c(d,6),c(d,8,j)]
  if aX(bG(k),b,3.13):return l,k
def ez(a,c):
 if(g:=ea(a,c))is b:return
 A=a+l*g
 for d in aJ,bo:
  if h:=cM(a,c,1,d):return h
  for f,e in(A,l),(j([0,k(-aq,A[1]),A[2]]),1):
   if cM(f,c,1,d)and(i:=cM(a,c if e<1 else f,e,d)):return i
def ew(e,a):
 if(f:=dR(a,i))is b:return
 for h in S(2):
  if(d:=dR(a,m))is b or not(g:=ez(d,f)):return
  a=yield e.e(*g[::c])
def eG(r):
 z=aH(R(r),2);m=_(150)*ag
 for p,j,a,n,G,H in cm(r):
  j+=I
  if(c:=x(p,j))<y:continue
  def h(o,g=0,C=1):u=1-o/c;F=cs(z,*ah(p*u+j*g/c,j*u-p*g/c-I));return bS(do(F,[1.]*C,'valid')==0)
  def w(o):return af*k(h(o,D*_(50)*af)for D in bi)
  i=ag*h(m);b=w(i-Y);f=ag*h(-m);v=av*a<f<1.3*a
  if b<.6*a and v:b=.93*a
  d=s*(i-b)/c
  if d<.03 and n>.8 and v and ac<a<Z and i<(A:=ag*h(m,0,bc(.8*a/ag)))<k(4*a,c):d=s*(A-a)/(c-a);b=a*(1-d/s)
  if.03<d<ar and ai<b<B:
   q=ab(G,H,d);yield*q,d,a*(1-d/s),b,n
   if f>e(Z,2*a):
    g=w(Y-f);t=.9*g;l=s*(i-b+f-t)/(c+f-t)
    if ay<(E:=g*(1-l/s))<au*b and aq<l<ar:yield*q,l,E,b,au*n
def cP(q):
 d=[ab(j,k,ag)for l,m,v,w,j,k in cm(q)if.034<v<.046]
 for j,k,t in bw(q,300):
  b=bI(*t.T,ag);o=L(b)
  if.0036<o<.0065 and o>av*h*dj(b)[1]**2:
   s=ab(j,k,ag)
   if all(H(s,b)>aE for b in d):n(d,s)
 i=[]
 def r(u):return e(u,key=f,default=[])
 for l,m in V(d):n(i,r(g for g in i if.069<l-g[c][0]<.104 and a(m-g[c][1])<E)+[(l,m)])
 p=r(i);return p if f(p)>1 else[]
bx=lambda a,c,b=l:bI(*(a[:,0]+b).T,c)
def dY(t,u):
 def s():
  T=L(o)
  def m(H):return((bx(H,E,[O,P])-K)@N).T
  for k in 1,0:
   J=[]
   for H in U[k]:
    C=L(H,i)
    if C>e(3,E*T):
     w,G=p(m(H),1)
     if a(w)<aF*F and a(G)<.3*D:n(J,(C,G/D))
   if J:
    c,G=e(J)
    if any(C>.66*c and a(G-Y)>.22 for C,Y in J):return 8
   if k:j=J
  if J:
   if z(R[I>aF*D])<au*F and G<ap:return 4
   if a(G)<y and c>aq*T:return 0
   if a(G)>B and(not j and c>aJ*T or any(a(G-Y)<aJ for C,Y in j)):return 6 if G<0 else 9
  if F<at*D:return 1
  for S in U:
   H=e(S,key=L);_=[(0,0)]*2
   if f(H)>3:
    C,Q=m(H)
    for x,aa,l,v in dK(H,i):
     if a(Q[l])<=.38*D:r=bg(C[x]+C[aa]>=0);_[r]=e(_[r],(v/256,Q[l]))
   (V,ab),(Z,q)=_
   if e(V,Z)>=4.5:break
  if d.any((R<-.38*F)&(I>0)&(I<.18*D))and Z>e(4,au*V)and q>0:return 5
  if z(R[I<-.27*D])<.72*F:return 7
  if ab>0>q and Z>2.5:return 2
  return 3 if V>3 else b
 for G,u,(O,P,F,D,H)in cF(u):
  if not 95<H<650:continue
  u=G[P:P+D,O:O+F]==u;Q=t[P:P+D,O:O+F].sum(2);J=cv(Q[u],90);U=[aZ(u&(Q>=S*J),i,i)for S in(.7,.86)];o=e(U[0],key=L);u=bx(o,E,[O,P]);K,(F,D),C=di(u)
  if F>D:F,D,C=D,F,C-90
  if not X<D<bp or F<ai:continue
  C*=h/be;N=cz(M(C));R,I=((u-K)@N).T
  if(g:=s())is b:continue
  if g in(1,7):
   u=u[I<D*aK]
   if f(u)<4:continue
   C=(aM(cu(d.cov(u.T))[1][:,0])+A)%h-A;N=cz(M(C));K=K-bs*N[:,1];R,I=((u-K)@N).T
  u=R[a(I)<aw]
  if f(u)>1 and z(u)>aw:yield g,*K+aP(u,N[:,0]),W,C,bD(z(u))
def ek(a,h):
 d,k,l=bF(a);g=k>110;e=R(a)|(aH(g&(l>200)&(d>=4)&(d<=13),1,i)>0);b=bR(dY(a,e))
 if f(b)<f(h):
  for c in dY(a,e&g):
   if all(H(c[1:],j[1:])>.028 for j in b):n(b,c)
 return b
def dH(H,I=m):
 h=de(H,3,i)[:,0];r=bb(h,c,0);u,w=(r-h).T;K=bS((h[:,1]+r[:,1])/2-.3*a(w)+aF*a(u));F=bS(-u-.7*a(w));E=Q(*h.T);k,q=[E[[z,(z+1)%f(h)]]for z in(K,F)];D,M=k[1]-k[0],q[1]-q[0];d=x(*D)
 if not aU<d<ar or(G:=x(*M))<d:return
 B=D/d;g=s*(1-d/G)
 if not Y<g<.17:return
 g=C(g,l*d,.58*d)
 if I:
  n=E+ax
  for y in k+ax:o=s*(1-n@y/(n*n).sum(1));J=U(n*(1-o[:,b]/s)-y,axis=1);L=(J<aw)&(o>v*d)&(o<.58*d);g=e(g,*o[L],0)
 j=p(q,0);j=j-(j+ax)*g/s;A=p(k,0);t=(j-A)@T(B)
 if aJ<t<.3:return(A+j)/2,B,d,t,g
def dJ(F,K,G=0):
 n,m=az(q.drawContours(d.zeros(F.shape[:2],aQ),[K],0,1,c));O=bI(m,n);Y,K,K,K=bH(O);B,S=M(K);K=(O-Y)@B;U=a(K)<.23*z(K)
 if U.sum()<10:return
 b=z(O[U]@S)<bo
 if b:B=cu(d.cov(O[U].T))[1][:,1];S=T(B)
 o=j([B,S]).T;V,f=((O-Y)@o).T;L=z(V)
 if not bq<L<.26:return
 v=aP(V);V=V-v;_=[V*H>.19*L for H in bi];t=z(f[U]);r=[-D.sum()for D in _]
 if e(r)>-5:return
 P=(Y+ax)/s;Q=t/(1+.7*a(P@S));N=Q*(.95 if b else av);R=Y+B*v+aP(f[U],S)-P*N/2;L-=N*a(P@B)
 if not(bh<Q<.084 and.07<L<.23):return
 if b:
  X=[z(f[D])for D in _]
  if e(X)<=e(.039,1.55*t):X=r
 else:K=cR(O,.78*N/s)-R;x,K=(K@o).T;X=p(F[n,m],1);K=[(a(K)<.22*Q)&(E>aK*L)&(E<.4*L)for E in(-x,x)];X=[p(X[D])for D in(K if all(map(d.any,K))else _)]
 x=1 if X[1]>X[0]else c;K=e(W,.48*N);k=aV*Q
 if k>Z:
  K=cR(O,l*N/s);g=K-R;w=g@B;y=cb(aF,1-(w/(at*L))**2);K=d.cov(K.T,aweights=y)-d.outer(P,P)*N**2/u;J=cu(K)[1][:,1]
  if a((I:=J@B))>.94:B=cc(I)*J
  h=T(B);K=C(aF*(G-L),0,aw);K=C(dn(w,weights=y),-K,K);X=a(g@B-K)<W;i=Z
  if X.sum()>=8:k,X=cv(g[X]@h,[3,97]);R=R+B*K+h*(X+k)/2;i=C(X-k-av*N*a(P@h),.048,.064)
  K=.36*i;k=aV*i
 X=aM(x*B)+A;return(*R,K,X,k),Q,L
def eu(g):
 j=R(g);a=[]
 for l in 0,2,4:
  c=V(aZ(aH(j,l)),key=L,reverse=i)
  if not c:return
  b=dH(c[0][:,0],i)
  if not b:continue
  e=[k for d in c[1:]if L(d)>=300 and(k:=dJ(g,d,b[2]))]
  if f(e)>f(a):h,a=b,e
  if f(a)>=4:break
 if a:return h,a
def bJ(o,p,k,j,l,m=b):
 d=[]
 for q in 0,h:
  f=dQ(o,p,k,aV*j,l,.24,m or j,q)
  if f:
   g=bM(f);i=a(ca(g))
   if e(i)<=h:n(d,(a(g[0])+a(g[c])+aR(i),f))
 if d:return bj(d)[1]
bM=lambda a:[b[0][5]for b in a]
cp=lambda b,d:[(a,c)for a in b for c in d]
dx=lambda d,c,b=0:k(H(d,(e,f))-l*(a+b)for a,e,f,*g in c)
def cT(R,b,i=0):
 for g,h in cp(S(-3,4),S(-8,c)):
  j,f=e=g*Y,h*Y;J=.44-x(.3+a(j),f+v-i)
  if J<0:continue
  d=dx(e,R,b);yield k(d,J,f+.39-b/2),e,d
def ck(a):c,b=M(a);return j([-b,c])
cG=lambda a,b:a[0]*b[0]<0 and dL(a,b)>.495
def ey(A,L,C,H,W,T,_,P,U):
 i=bT(_,C);m,aq,z,w,q,p,S=i;x=_[0];_=A[0][0][6];a_(A,L,C,W,T,P,U,i);(o,n),(g,f),s,(i,n),n=A[-5:];J=g[6]
 if P<0:
  for i,m,_,W,n,P,n in N(o,g,7)[1:c]:
   U=dq(m,_,W);U=[L*.3-U*t(i),-v+U*r(i)]-x;_=ck(i-F(t(P)*t(m-_-W),r(P)))[0];_=U+j([-l,0,l])[:,b]*T*_
   if D(bn(*cb(0,[a(_@z)-q-ae,a(_@w)-p])))<=bo:
    w,x=[aa(L,*M[:2],S+aK,0,J)for M in(C,H)]
    if w and x:w[5],x[5]=o[5],g[5];A[-4:-3]=[(w,u),(x,f),(g,u)]
    break
  return
 I=x-w*(p+y);d=g[0]-F(t(g[5])*r(cU(g)),r(g[5]))
 def Q(M,f):return aa(L,*M[:2],S+f,d,J)
 if E:=Q(I,G):
  x,w=V((o[5],g[5]));E[5]=k(w,e(x,E[5]));A[-4:-3]=[(E,cr(I,C,u)),(g,cr(I,H,14))]
  if J>aG(X)and a(m)>q+B and aq>-p:
   Z=I+z*cc(m)*(q+K)
   if Y:=Q(Z,.145):Y[5]=l*(o[5]+E[5]);A[-5:-4]=[(Y,cr(Z,C,15,al)),(E,22)]
 if H[2]<S and(R:=Q(H,aA))and e(a(R[5]-g[5]),a(R[5]-s[0][5]))<h:w=k(i[c],(W+aD)/ak);A[-3:c]=bW(R,s[0],w,11,4,7,10,3);A.insert(-5,s)
 if U or P<2 and A[0][0][6]<_:
  for w,((m,n),(i,x))in O(am(A,A[1:]),1):
   if m[6]==i[6]==J:_=a(i[0]-i[5]-(m[0]-m[5]));W=e(a(cd(i[1:4],m[1:4])));A[w]=i,e(x,bU(17*_),bU(15*W))
def bT(e,i):f,a,d,g,h=e;c=T(a);b=i[:2]-f;return b@a,b@c,a,c,d/2,g/2,h
def a_(E,D,A,F,H,B,I,J):
 S,P,c,V,R,O,x=J;Y=A[3];(N,b),(M,b),(J,v),(b,s),(y,b)=E[:5];K=N[6];U=J[6];d=aN(Y);f=bB*K;_=f*a(V@d);o=a(dq(*(M+aq*(j(N)-M))[1:4])-w(D,A));z=aV*F>Z or B>1 or B>=0 and(B!=1 and(I or o*a(t(M[5]))>=(ak*K-W-F)/2)or o*a(r(M[5]))>=G*H)
 for L in i,m:
  if L:
   if B==1 or not R<a(S)<R+G or a(P)>O+e(bp,_+ap):continue
   C=c*cc(S)*(R+aq-a(S))
   if P<-2*O/3:C-=V*(O+aT+P)
   if P<-O and e(-P-O-_,a(S)-R-ae-f*a(c@d))<.03 and A[4]>X:K=k(K,(A[4]/aV+ao)/ak);C-=V*_
  else:
   if not z:break
   K=N[6]
  for n in Y,Y+h:
   Q=aa(D,*A[:2]+C,x+br,n,K)if L else N;T=aa(D,*A[:2],.053 if L else.068,n,K)
   if not Q or not T or a(Q[5]-T[5])>=h:continue
   g=a(T[5]-M[5])
   if L:
    if g>l or a(Q[5]-y[5])>=h:continue
   elif g>=l:continue
   q=N[6]-U;p=bU(32*q);K=bW(T,M[:6]+[K],U,15 if K<N[6]else 9+L,7,(v if q<=.3 else p)if L else e(8,p),7-L,2*(not L or B==3));E[:4]=[(Q,u)]+K+[(Q[:6]+[U],u if L else s)];return
def es(j,p,l,n):
 f=ck(j[3])
 for h,o,k in n:
  g=ck(h[3]);b=d.vstack((f,g));c=a(b@cd(j[:2],h[:2]));c-=a(b@f.T)@[l/2,p/2+aj];c-=a(b@g.T)@[k/2,e(aE,o/2)]
  if e(c)<E:return m
 return i
def et(N,_):
 g,r,q,e,l=_;I=1 if g[0]>0 else c;k=[[]]
 for D in V(N,key=lambda K:-K[1]):
  if D[1]>e-W or D[2]>q+E:continue
  F=k[c]
  if F and D[1]+aR(B+E for J,B,J in F)>e-an:n(k,[])
  n(k[c],D)
 for t,F in O(k):
  s=(e-aR(B for J,B,J in F))/(f(F)+1);u=e/2-s
  for _,(d,B,b)in O(F):
   v=aM(r)-A;j=u-B/2;u-=B+s;o=l+(.031 if aV*B>Z else an)
   if b+ay<q:
    if not t and not _ and Y<B<.067:
     p=e/2-(B+aD)/2-E
     if p>aj:j=C(j,-p,p);o=Z
    elif t and F[0][1]<X and a(j)+B/2+aE<e/2:o=l-E
   M=*g+T(r)*j,o,v;R=l+.148;m=bJ(I,d,M,B,R);x=[]
   if not m or w(I,d)>=.495:
    P=-I;Q=[D for D in N if D[0]!=d];_=[(.28,*g)]+[(S,*K[:2])for K,J,S in Q]
    for z,y,_ in cT(_,b):
     i=_<bh
     if i and(z+b/2<ac or H(y,g)<G+b/2+bh):continue
     for _ in 0,1,c,2:n(x,(i,aE*a(_)-z,(*y,d[2],v+_*h/2,d[4])))
   for i,J,L in V(x,key=lambda K:K[:2]):
    if i and not es(L,B,b,Q):continue
    _=bJ(P,d,L,B,G)
    if _ and(U:=bJ(I,L,M,B,R)):yield P,_,d,L,B,b,c;yield I,U,L,M,B,b,1;break
   else:
    if not m:continue
    yield I,m,d,M,B,b,0
   N.remove((d,B,b))
def cO(q,t,f,c,g=b):
 e=b
 def N():
  yield from(j for o,o,j in bw(q,150))
  if not g or e or f>X:return
  O,P,o,M,I,w,o=bT(g,t)
  if P>-w-X or a(O)>I+c:return
  s=R(q);C,B=az(s);z=(Q(B,C)-g[0])@M>-w-aj;s[C[z],B[z]]=0;yield from(j for j in aZ(s)if L(j)>=150)
 for J in N():
  if not(K:=dJ(q,J)):continue
  d,n,E=K;v,x,i=t[2:];m=H(t,d);F,G=n/f,E/c
  if m>c/2+f or not(.6<F<1.5 and.6<G<1.4):continue
  u=d[3]-x;p=(u+A)%h-A
  if g:
   if f<X and.28*c<m<l*c and a(G-1)<y and a(F-1)<aq and r(u)<-.9:p=u
   elif m>.28*c or a(p)>at:continue
  D=m+a(E-c)+2*a(f-n)
  if not e or D<e[0]:
   if g:i=k(i,d[4])
   elif k(f,n)>ae and d[4]<i-ag:i=d[4];v=k(v,d[2])
   e=D,(*d[:2],v,x+p,i),n
 if e:return e[1:]
def ev(l,g):
 c,e,n,k,q=g
 for b,b,h in bw(l,4000):
  if not(o:=dH(h)):continue
  d,f,m,j,b=o
  if a(n-m)<aj and a(k-j)<.028 and(p:=H(d,c))<aU and(i:=e@f)>.78:
   if p>ay or i<.998:c[:],e[:]=d,f
   return
def dI(g,J,K,F,D=b,U=0,T=0):
 H,i=ck(J[3]);y,g=az(R(g));y=Q(g,y,ai if D else v*K)-J[:2];h,B=y@H,y@i;w=(h>.31*F)&(h<.56*F)&(a(B)<Y)if D else(a(h)<F/2)&(a(B)<X);h,B=h[w],B[w]
 if f(B)<20:return
 if not D:
  q=N(-F/2,F/2,16);Z=d.digitize(h,q);x=j([z(L)if f((L:=B[Z==V]))>3 else 0 for V in S(1,16)])
  if d.count_nonzero(x)<u:return
  I=C(dn((q[:c]+q[1:])/2,weights=x**2),-.18*F,.18*F);B=B[a(h-I)<ay]
  if f(B)<10 or a(I)<bo*F:return
 m,l=cv(B,[1,99]if D else[3,97]);G,n=l-m,(l+m)/2
 if D:
  if k(l,-m)<e(K,aS)or G>.071:return
  g,y=h[B<m*au],h[B>l*au]
  if k(f(g),f(y))<4:return
  g,L=map(ba,(g,y))
  if a(g-L)>.013:return
  I=(g+L)/2
 elif not au*K<G<1.65*K or a(n)>aw:return
 p=J[:2]+H*I+i*n
 if not D:return(*p,*J[2:4],J[4]-ag),I
 y,x,r,i,s,t,M=bT(D,p);g=bB*k(1,aG(aV*G)+.24);o=t-G/2-E
 if o<0 or I>s-aB or e(a(y)-s,a(x)-t)<g+ai:return
 O=*p,W,J[3],aV*G;P=*D[0]-r*I+i*C(U-n,-o,o),M+an,aM(r)-A
 if _:=bJ(T,O,P,G,M+.148):return _,O,P,G
def ex(E,j):
 if not(R:=eu(j)):return
 h,N=R;M,w,U,V,C=h;D=C+.148;E.h=24;F=[]
 def S():
  yield from et(N,h)
  for l,i,c,g,s in F:
   if not(q:=cO(j,i,c,g,h)):continue
   b,p=q;x,z,K,O,I,J,K=bT(h,b)
   if a(x)<I+ap and a(z)<J+Y:continue
   v=p<X and dI(j,b,p,g,h,s,l)
   if v:m,b,d,p=v
   else:o=y*g if p<X else 0;x,z,T,u,P=b;b=x+o*t(u),z-o*r(u),e(W,T-bs),u,P-(aW if o else 0);B=k(c,p);d=*M+O*s-w*o,C+(.031 if aV*B>Z else an),aM(w)-A;m=bJ(l,b,d,B,D,p)
   if m:yield l,m,b,d,p,g,3 if v else 2
 for l,m,i,d,c,g,f in S():
  G=f==3;B=i;q=cO(j,i,c,g)if f==1 else not f and c<X and dI(j,i,c,g)
  if q:
   b,o=q
   if f or a(o)>c or r(i[3]-d[3])<-.7:
    H=d if f else(*d[:2]-o*w,*d[2:])
    if L:=bJ(l,b,H,c,D):
     G=not f or c>ae and b[4]<i[4]-ag
     if f:B=b
     m,i,d=L,b,H
  ey(m,l,i,d,c,g,h,f,G);s=bT(h,d)[1]
  if not(Q:=E.i(m,l,aI,1300)):
   if f>1:continue
   return
  j=yield Q
  if f>=0:
   ev(j,h)
   if f<2 and cO(j,B,c,g,h):n(F,(l,B,c,g,s))
aP=lambda a,b=1:b*(o(a)+D(a))/2
def dZ(S):
 I=A=b
 for y,y,u in bw(S,500):
  q=bI(*u.T,aA);y,W,H,P=bH(q,1)
  if not.19<W<.36:continue
  m,h=M(P);j,O=q@m,q@h
  if z(O[j<D(j)+.07])>z(O[j>o(j)-.07]):m,h=-m,-h
  J=de(u,2.5,i)[:,0]
  if G<H<.26:
   d=Q(*J.T);g=U(d-bb(d,1,axis=0),axis=1).argmax();t=(d[g]+d[g-1])/2;F=d[g]-d[g-1];k=T(F)/x(*F)
   if k@m<0:k=-k
   e=Q(*u.T,.038);r=(t-e)@k;v=o(r);r=v-r
   if.22<v<.34:
    s=e[(r>ac)&(r<B)]
    if f(s)<2:continue
    E=T(k);V=(s-t)@E;n=t-(v-Z)*k+aP(V,E);n+=C(w(c,n)-l,0,.034)*k;I=n,aM(k),t-n
  elif bo<H<K:
   j=q@m;N=D(j);j-=N;s=q[(j>an)&(j<.113)]@h
   if f(s)<2:continue
   n=m*(N+.073)+aP(s,h);e=Q(*J.T,aA);p=(e-n)@h
   if-D(p)>o(p):h,p=-h,-p
   g=(bO(p,bb(p,1))+l*a((e-bb(e,1,axis=0))@m)).argmax();R=(e[g]+e[g-1])/2;d=e[g]-e[g-1]
   if d@T(h)>0:d=-d
   L=x(*d)
   if ae<L<G:A=n,aM(m),R-n,aM(d),L
 return I,A
cE=lambda b,a:j(M(a)).T.copy()@b
def dT(d):f,g,e,c=d[:4];a=c+.265;a+=2*h*bc((g-a)/(2*h));b=aj*aN(a);return f+b,a,e-b,c
def dU(O,l,aY,u=0):
 B=d.inf;s=b
 for g in N(-.36,.6,25):
  i,p=M(g);q,j=aY@i,aY@p;I=aP(j);m=(D(q)-.058-u)*i+I*p;r=m-cl(O,g)
  if w(c,r)>v or w(c,r+.064*i)>.464 or r[1]<-ar:continue
  P=(g+A-l[3]+h)%(2*h)-h;J=cE(l[2],P);L=j.argsort();T=ca(j[L]).argsort()[::c]+1
  for F in S(1,k(3,f(q))+1):
   U=cw(T[:F-1]);x=[];t=X*a(g)+.013*F+e(0,z(j)-K)
   for G in d.split(L,U):H=j[G];E=aP(H);V=(o(q[G])+.063)*i+E*p-J;R=m+C(E-I,-ac,ac)*p-J;Q=z(H);t+=e(0,Q-.056)+y*Q;n(x,(V,R,D(q[G])-m@i))
   if t>=B or any(not aU<w(1,G)<v or G[1]<-.34 for U in x for G in U[:2]):continue
   B=t;s=m,g,x,l[1]+P
 if s or u>=aK:return s
 return dU(O,l,aY,u+aJ)
def cj(i,j,h,g=m):
 d=_(-.052,ae,af);e=N(-.062,.062,25);k=cS(R(i),j,h,d,e,0,m);b=bS(~k,axis=0);a=d[b[b>4]]
 if f(a)<u:return
 c=bD(ba(a))
 if g:return c,F(-cZ(e[b>4],a,1)[0],1)
 return c
def bG(d):
 a=[]
 for c in d:
  if c[0]is b:return
  n(a,c)
 return a
def bk(e,f,h,i,g,d,b,c=0):
 a=aa(e,f,h,i,0,g,c)
 if a:a[5]=b if c else a[0]-b-A
 return a,d
bL=lambda c,g:[((b,f),e(d,a))for(b,d),(f,a)in am(c,g)]
def aX(c,g=b,i=3.14):
 if not c:return
 d=bM(c);j=-h*bc((e(d)+k(d))/(2*h))if g is b else h*bc((g[5]-d[0])/h)
 for f,l in c:
  f[5]+=j
  if a(f[5])>i:return
 return c
ch=lambda e,d,f,c,b,a,g:bX(e,(*d,f),[*t(a)*c,-r(a)],[*b,0],g)
def J(e,h,i,d,g,c=0,f=m):
 a,b=r(c),t(c)
 if f:a,b=b,a
 return bX(e,(*h,i),[*d*a,-b],(1 if f else-e)*j([*d*b,a]),g)
def co(i,o):
 g=[]
 for f,k,b,e,m,d in o:
  for j in 1,c:
   if d:l,p=M(b);a=ch(i,f,k,-l,-j*p,d,e)
   else:a=aa(i,*f,k,b+j*h/2,e)
   if a:break
  else:return
  a[5]+=h*bc((a[0]-b-A-a[5])/h);n(g,(a,m))
 return aX(g)
def eB(u,m,p):
 a,d,z,r=p;n=j([ae,-.333]);o=d+(y-r+h)%(2*h)-h;f=[]
 if w(c,a)>.497:a=a-Y*aN(d);k=j([-.3,-v]);b=k+.425*(a-k)/w(c,a);f=[P(b,aS,d,19)]
 elif x(*m[0]-a-z)<.19:l=a-m[0];b=a+.075*l/e(ad,x(*l));f=[P(b,aS,d,18)]
 else:b=a
 for g in.143,y,.073,.048:
  if not aa(c,*b,g,c=0):continue
  s=bK(a,aB,d,11,14,g,24)[::c];t=b+.38*(j([-aF,-aF])-b);q=[P(b,g,d,17),P(t,bQ,d,23),P(n,bQ,o,48)]+bK(n,aS,o,23,10,.103,14)
  if A:=co(c,s+f+q):u.c(A,c);return i
def dz(k,o):n,i,m=o;j=aN(i);l=n+m;h=N(-.259,-.188,49);d=_(-ap,.051,ad);g=cS(R(k),l,j,h,d,bz);f=d[g.argmax(1)];e=d[::c][g[:,::c].argmax(1)];b=e-f;a=(b>aD)&(b<bA);return h[a],(e[a]+f[a])/2,b[a]
def dC(x,d,e=m):
 s,i,h=d;k,l=M(i);q=s+h;b=w(c,s)>.46;u=.029 if e or b else bz;o=.76 if b else.72;t,A,z=dz(x,d)
 if f(t)>=20:
  g,v=cZ(t,A,1);j=C(-h@k+e*.013,-.241,-.192);r=v+g*j;n=a(r+h@l)
  if a(g)<=y and n<=aB and(b or e or a(g)>=.03 or bB*.62-ai-ba(z)/2-n<=af):p=q+j*k+r*l;return p,i+F(g,1),q-p,u,o
 return(*d,u,o)if e or b else(*d,.034,.62)
P=lambda d,e,a,c,b=0:(d,e,a,aG(.019),c,b)
bK=lambda b,d,a,f,g=9,e=ak,h=15,c=.62:[P(b,d,a,f),(b,d,a,c,g,0),(b,e,a,c,h,0)]
def dV(f,g,e=.62,a=ak):b,d=f[:2];return bK(b,g,d,11,15,a,26,e)[::c]+[P(b,a,d,18)]
cl=lambda a,b:cE(a[2],b-a[1])
def dO(e,h):g,b=h[:2];c=aN(b);d=cl(e,b);f=d@c;a=.071;return c,g-d,a,(1-r(a))*f,e[3]+t(a)*f-bs
def bZ(H,E,Q,N=0,D=b,I=0,V=i):
 Z,L,r,p=Q;o=r[c][0];A,S,W,z,X=dO(H,Q);u=T(A);M=S+(z+I)*A;q=cl(E,p);_=E[2]@aN(E[1]);g,h=[],[]
 if D:z,x,v=D;B=next(S for S in(.037,an,0)if not S or w(c,M+S*A)<.458);j=z+(x+.061)*A+v*u-q;f=z+(B-k(ak,.118+(z-Z)@A-I))*A+C(v*at,-.037,.037)*u-q;r=[(j,f,B)];J=58 if x>G else 42
 else:g=dV(H,*H[3:],.068 if w(c,H[0])>.46 else ak);h=dV(E,aB);J=71
 def R(Z):return P(M+Z*A,X,L,1,W)
 s=0
 for v,(l,f,B)in O(r):
  if not D:B=k([.064]+[Y-ao for U,U,Y in r[v+1:]]);f=f+(B+N-.097)*A
  j=p
  if V:z=l-f+N*A;j+=C(F(z@u,z@A),-.48,.48);z=q-cl(E,j);l,f=l+z,f+z
  z,x=(25,15)if D else(37,18)if v else(39,19);h+=[P(l,ak,j,z),P(l,aB,j,x)]
  if D or v:g+=[R(s)]*2
  else:g+=[P(M,ak,L,39),P(M,X,L,19,W)]
  for z in bY(J):z=l+z*(f-l);x=C(1-(z-f)@A/.113,0,1);v=.24*x;n(h,P(z,aB+aw*x+_*t(v),j,1,v));n(g,R(s+(B-s)*x))
  h+=[P(f,h[c][1],j,6,.24),P(f,ak,j,14 if D else 19)];g+=[R(B)]*2;s=B
 z=(o+q-Z)@A-I-B;o=o+e(0,.138-z)*A;h+=[P(o,ak,p,24 if D else 36)]+bK(o,aS,p,18);z=S+(I+B)*A;g+=[g[c]]+bK(z,H[3],L,15);K=co(1,h)
 if V and(not K or any(J==1 and e(a(cd(d[:6],_[:6])))>y for(_,U),(d,J)in am(K,K[1:]))):return bZ(H,E,Q,N,D,I,m)
 return co(c,g),K,B
cJ=lambda b:j([a[:2]for a in cH(b,i)if a[2]<.032])
def dA(q,h,c,r=m,U=m,B=b,Q=m):
 l=cj(q,h,c,i)
 if not l and not r:h=h-.064*c;l=cj(q,h,c,i)
 if not l:return
 R,C=l;d=h+R*c
 if r and.2<a(C)<at:c=cE(c,C)
 S=T(c)
 if U:
  x=[(t,u)for y in cJ(q)if K<(t:=(y-d)@c)<ar and a((u:=(y-d)@S))<.18]
  if x:G,L=e(x);return d,G+aA,L
 t=_(*(-Z,bA)if r else(-.036,.132),.0025);u=_(-.092,.093,.0025);P=cS(q,d,c,t,u,E);v,A,f=bF(P);N=(f>120)&((v<4)|(v>34)|(v>15)&(A>165)|(f>205)&(A<36));w=[];g=[]
 for V,I,J in dS(N,26,730):
  s,f=t[I],u[J]
  if p(s)>(-bz if r else-aj):
   n(w,(o(s),D(f),o(f)))
   if p(s>0)>aF:n(g,(aP(f),o(s)))
 if w:
  z,M,H=j(w).T
  if B and o(z)<Y and g and e(g)[0]-k(g)[0]>B:F,O=(e if Q else k)(g);return d,O,F
  return d,o(z),(D(M)+o(H))/2
def eh(g,h,l,d,e):
 m=h[0]+h[2];k=cj(g,l,d,i);c=cj(g,m,e)
 if k:
  n,o=k;p=F(d[0]*e[1]-d[1]*e[0],d@e)
  if c is not b and a(c)<.027 and a(o)>.26 and a(o-p)<aq:return b,c
  if a(n)<aA or c is b or a(c)>ay:return n,b
 elif H(l,m)>B:
  j=dz(g,h)[1]
  if f(j)>=30 and a(ba(j))<ac:return b,.0
 return b,c if c is not b and a(c)<=aj else b
def eC(d,g):
 h,e=dZ(g);_=cJ(g)
 if not(h and e and f(_)and eB(d,h,dT(e))):return
 d.h=0;g=yield d.e()
 for n in S(4):
  h,e=dZ(g)
  if h and e and w(1,e[0])<v and aT<x(*e[2])<.19:break
  if n==3:return
  g=yield d.i([(d.f,10)])
 K=cJ(g);Z=e[4];e=dT(e);B=h;Q=g;h=dC(Q,B);l=dU(h,e,K if f(K)==f(_)else _)
 if not l:return
 k,j,A=bZ(h,e,l)
 if not(k and j):return
 g=yield d.i(bL(k,j)[:6]);L,D=l[:2];o=aN(D);M=aN(B[1])
 for n in S(2):
  p,N=eh(g,B,L,o,M)
  if p is not b:break
  if not n:
   if N is b:p=0;break
   r=dC(Q,B,i);r=r[0]+N*M,*r[1:]
   if E:=bZ(r,e,l)[0]:
    if s:=d.i([(k[4][0],13)]+E[:6],c,b,950,bL(E,j)[6:]):h,k=r,E;g=yield s;continue
  for X,W in(d.f,9),((k[4][0],j[4][0]),15):d([[*H[:6],.62]for H in X],W)
  yield d.i();return
 if p:
  J=bZ(h,e,l,p)[:2]
  if all(q and a(q[5][0][5]-H[5])<ai for q,H in am(J,d.f)):k,j=J
 g=yield d.i(bL(k,j)[6:-3]);F=L+(A+p)*o
 for n in S(2):
  for R in Z,b:
   if not(I:=dA(g,F,o,m,R and not n and d.h<=753,R,n)):break
   y,z,t=bZ(h,e,l,0,I,A)
   if y and z:break
  else:break
  if not I or not aX(y,d.f[0])or not aX(z,d.f[1]):break
  C=bL(y,z)
  if not(s:=d.i(C[:-3],0,b,950,C[-3:])):break
  k,j=y,z;A+=t;F=I[0]+t*o;g=yield s
 G=dA(g,F,o,i)
 if G and-aD<G[1]<ao:
  t=G[1]+aD;T,U,Y,T,V=dO(h,l);O=U+(A+t)*o;q=co(c,[P(O,V,D,18,Y)]+bK(O,h[3],D,u))
  if aX(q,d.f[0]):
   C=bL(q,[j[-3],(j[-3][0],u),*j[-2:]])
   if s:=d.i(C,0,b,950):yield s;return
 yield d.i(bL(k,j)[-3:])
def eE(l):
 f=[]
 for b,h,e,c in cQ(D(l,2)>155,650,bQ,a=i):
  b=j(b)
  if bq<e<aT and aT<h<G:return b,c,.029,bQ,.135
  if aj<e<.038 and G<h<.18:
   for g,d in f:
    if a(c-d)<Z and.046<x(*b-g)<Z:k=(b+g)/2;return Q(*ah(*k,bQ),.161),(c+d)/2,ao,.161,.115
   n(f,(b,c))
def ed(A,k,h,I,x,w):
 v=N(-.042,.042,41)
 def r(C,G=m):
  l,t=bt(d.floor(ah(*cY(C,c,0),bP)),bg)
  if D(l)<0 or D(t)<0 or o(l)>=bf or o(t)>=480:return da(l)
  return bV(A[t,l],*(230,205,43)if G else(221,190,40))
 if w:
  g=_(.041,.097,ad);y=r(cK(k,h,g,N(-.043,bo,45)),i);f=bO(p(y[:,:22],1),p(y[:,22:],1));s=g>=.068;e=o(f[s])
  if e>av and e>o(f[~s])+aq:return k+p(g[s&(f>=.85*e)])*h,.46
 g=_(-E,.0121,ad)
 for u in ae if x else aJ,0:
  a=k+u*h;f=p(r(cK(a,h,g,v)),1);e=o(f)
  if e<.6:continue
  if x and u:
   a=a+p(g[f>av*e])*h;C=j([-aS,0,aS])[:,b]+j([bN,0,af]);H=j([a,k])[:,b,b]+C[:,:,b]*h;B,n,F=p(r(H[:,:,:,b]+v[:,b]*I),(2,3)).T;q=n-cb(B,F);z=q[0]<0 if w else q[0]<-.2 and n[0]<.7
   if z and q[1]>.35 and n[1]>.8:a=k
  return a,.36
 return b,b
def d_(p,F,G,S,Y,X,C,r,q=0,Q=.36):
 a=p+q*F;p=1 if C else c
 def i(A,E,g):N,O,J=E;x,F=M(O);d=1 if C else-A;u=-W if C else-.023 if A<0 else aB;return ch(A,N+u*F,J,d*F,d*x,r,g)
 def R(t):
  for A,E,g,L,*D in t:
   if D and D[0]is not b:
    N,O,J=D[0];m,s,w=E
    for H in bu(_(1,L+1)/L):o=1-(1-H)**3 if f(D)>1 and D[1]else H;yield i(A,(N+H*(m-N),O+H*(s-O),J+o*(w-J)),g),1,A
   elif E is b:yield aI[0],L,A
   else:
    k=i(A,E,g)
    if k or D:yield k,L,A
 z=X,Y,.192 if C else.205;q=X,Y,aJ;U=[(p,z,Q,30,b),(p,q,Q,36,z),(p,q,Q,5),(p,q,B,16),(p,q,B,7),(p,z,B,48,q)];P=[]
 if not C:p=j([0,-.255]);y=p,-h/2,.205;p=p,-h/2,.27;n(U,(c,y,B,98,z));P=[(1,p,.56,28,b),(1,y,.56,21,p),(1,y,aG(aw),17),(c,y,aG(ay),5),(1,y,B,5),(c,y,bd,10),(c,p,bd,19,y),(c,b,0,23),(1,p,B,21,y)];z=p;G-=h
 if not(a_:=bG(R(U))):return
 e=a,G,S+.106;n(P,(1,e,B,150 if C else al,z,C))
 if not(l:=bG(R(P))):return
 def V(T):Z=a+T*F;aX=Z,G,S+.106;K=Z,G,S+ac;v=[(1,aX,B,24 if T>W else 18,e)]if T else[];return bG(R(v+[(1,K,B,43,aX),(1,K,B,6),(1,K,I,15),(1,aX,I,22,K)]))
 if V(0):return a_,l,V
def eF(e):
 d=e[250:310,250:390]
 for c in(206,160,22),(156,118,27,14):
  for a in aZ(bV(d,*c)):
   if L(a)<320:continue
   f,g=ab(*a[:,0].T+250.5);b=f*aq/(g+I)
   if bq<z(b)<br:return C(aP(b),-aj,aj)
 return 0
def dE(a,e,f):
 d=[]
 for b in-a,a:c=b>=o(b)-1;n(d,ab(p(a[c]),p(e[c]),f))
 return j(d)
def eq(t,u,e,G,J):
 n=t[:,:,1]
 for F in aH((e>13)&(e<34)&(G>31)&(J>al),1,i),aH((n>120)&(q.subtract(n,t[:,:,2])>20)),u:
  for D,C,(z,I,L,B,z)in cF(F):
   if B<120 or L<80:continue
   l=D==C;a,s=az(l);w=a<I+65;r=dE(s[w],a[w],.347);c,d=p(r,0);g=(a>ah(c,d,aF)[1])&(a<ah(c,d,y)[1])
   if g.sum()<30:continue
   f=dE(s[g],a[g],.183)
   if o(U(f-r,b,1))>E:continue
   c,d=p(f,0);m=(f[1]-f[0])/2;v=x(*m)
   if.075<v<y and p(cs(l|u,*ah(c,d,N(K,ar,15))))>=.8:k=aM(m);return[(j([c,d,e]),v,*cD(H))for e,H in((.183,k+h),(.183,k),(.183+.082,k-A))]
def ep(h,j,b,e,c):
 m=j|(c<65)|(c<al)&(b>11)|(b>14)|(b<3)&(e>al);g=cm(h);a=bR(dD(m,g))
 if f(a)>=3:return a
 for l in(c<65)|(cy(h,7)>165),j&((c>=80)|(e>=80)),((b>14)|(b<4))&(e>64):
  for d in dD(l,g,i):
   if all(H(d,k)>k[3]+d[3]for k in a):
    n(a,d)
    if f(a)==3:return a
 return a
def dD(P,O,L=m):
 for P,h,j,z,w in bE(aH(P),m,i):
  if not(0<h<h+z<bf and 0<j<j+w<480 and 22<z<120 and 22<w<al):continue
  Z,V=ab(*P[:,0].T);V+=I;u=[(J,B,E+I,A)for B,E,A,J,G,H in O if h<=G<h+z and j<=H<j+w]
  if L and not u:continue
  B,E=p(Z),p(V);P=x(B,E)
  if P<y:continue
  d,f=B/P,E/P;P,h=Z-B,V-E;P=cz((P*f-h*d,-h*f-P*d));j,w,P=dM(P,500,80)
  if not L:H,G=divmod(bS(P-_(160)[:,b]*aJ),160);T,h=(G-80)*af,(80-H)*af;n(u,(0,B+T*f+h*d,E-T*d+h*f,P[H,G]*af))
  for J,B,E,A in u:
   R=x(B,E)
   if R<y or not aD<A<.078:continue
   W=(Z*B+V*E)/R;T=(Z*E-V*B)/R;X=D(W);Q=s*(1-X/(R-A))
   if not 0<Q<aT or J and Q<aD:continue
   Q=C(Q,.052,.082);l=A
   if A*(1-Q/s)>Y:P=T[W<X+aE];l=k(o(P),-D(P));Q+=C(s*(1-(X+l)/R)-Q,0,ay)
   U=1-Q/s;r=R*U;A*=U
   if not an<A<bp:continue
   t=bO.reduce([bn(T*K,W*K-r)for K in N(U,1,10)])-A
   if ba(a(t))>ay:continue
   P=q.getStructuringElement(2,(2*bc(390*A)+1,)*2);P=dl(w,2,P);V=dh(1-P,2,5);h=V[tuple(j.clip(0,159).T[::c])]*af;P=bO(t,.4*t+h);v=ba([bb(P,M)for M in S(-2,3)],0);v[W<R-.72*Q*R/s]=0;j=o(v);g=v>e(af,j*.7);P=F(E,B)
   if g.sum()>=3 and(j>aW or ba(h[g])>af):h=p(T[g]);w=p(W[g])-R;j=C(a(h)/(A+aE),0,1);j=1-Q*(.85-ar*j**4)/s;P-=F(h*j,(w+R)*j-r)
   h=A-(r-X);h=k(aF,F(h,Q))if A>Y and l<av*A and ay<h<.4*Q else.0;yield B*U,E*U-I,Q,A,P,h;break
bl=j([.0,.0,1.])
def cn(a,d,e):b,c=r(a),t(a);return b*d-c*e,b*e+c*d
def bW(b,c,g=G,e=20,h=u,f=10,i=26,d=0):a=c[:6]+[g];return[(b,e),(c,h),(a,f)]+[(a,d)]*bool(d)+[(b[:6]+[g],i)]
def dP(c,e):b,d,a,d=e;return(c[0]-b[0])*a[0]+(c[1]-b[1])*a[1]
def en(K,b):
 S=[[],[],[]]
 for A,B in cp(b,bi):
  b,m,j,i,o,s=A;p,q=b-i*r(o),m-i*t(o);u=w(B,(p,q));b=bd if i>Y else v;x=[[],[],[],[]];U=cN(j,i,[])
  for L,o in(1,o),(c,o+h):
   G,F=[aa(B,p,q,T,o,b)for T in(j-E,j+bq)]
   if not G or not F or a(F[5]-G[5])>h or(W:=cU(G))>.28 or not(_:=er(B,A,F[5],L)):continue
   J,y=_;X,M,o,m,s=y[c];z=M+i*o+(l*j-E)*m;N=w(B,K[0][0])<u and H((p,q),K[0][0])<cC
   for m,s,R in am(x,(0,1,2,2),(c,1,1,c)):
    C=K[s]
    if not(Z:=dG(B,C,R,L,X[5],U)):continue
    D,o=Z;D+=8*e(0,-dP(z,C)-l*C[1])
    if N:D+=1
    D+=4*W+u+aq*J;I=C[0][2],dP(A,C),B,A,C,R,L,F,G,y,o,z;n(m,(D,I))
  for s,m in O(x):
   if m:n(S[k(s,2)],bj(m))
 def Q(J,P):
  if J==3:return 0,[]
  N=Q(J+1,P)
  for D,I in S[J]:
   if(A:=I[3])in P:continue
   d,f=Q(J+1,P|{A})
   if(g:=D-10+d)<N[0]:N=g,[I]+f
  return N
 return V(Q(0,set())[1],key=lambda M:M[:2])
def el(A,J):
 y=J,R(J),*bF(J);e=eq(*y)
 if not e:return
 L=en(e,ep(*y))
 def Y(C,r=0):
  e=X-w-r;D=f(C)
  if D<=e:return C
  u=N(0,D-1,e);return j([d.interp(u,_(D),W)for W in am(*C)]).T.tolist()
 u=[];X=726+15*aR(B[3][5]>0 for B in L)
 for Z,(V,V,x,ag,v,au,ab,ad,ae,ac,at,ar)in O(L):
  w=220*(f(L)-Z-1);Q,P,z,V=v;M,F,y,r=ag[2:]
  if r:
   ah=cD(y)[0];aG,y=cn(r,ah,-bl);B=ag[:3]-F*ah+E*y;an,y=[bX(x,g,y,ab*aG,bd)for g in(B,B+.097*bl)]
   if an and y and a(y[5]-ac[0][0][5])<=h:ae,ad=an,y
  A.c(bW(ad,ae),x);S=[];K=[]
  for aw,B,af,y,D in ac:
   A(aw,D,x);A(A.f,5);C=Y(A.i(),70 if K else al);X-=f(C);av=yield C;y=j([af,y,cg(af,y)]);n(K,(av,B,y,y@([.0,-I,s]-B)))
   if m:=dF(K[c],M,F):n(S,m)
  y=cN(M,F,S)
  if not y[2]or k(B[0]for B,*V in S)<1.5*F:
   T=[dF(l,M,F,J)for l in K]
   if all(T)and aR(v[2]for v in T)>3 and(b:=cN(M,F,T,i))and U(cd(b,y))>bh:y=b
  if y[2]:y=eo(y,J,*K[c])
  y=dG(x,v,au,ab,A.f[(x+1)//2,5],y,u,e[2])
  for y,(W,D)in O(y[1]if y else at):
   if r:
    if y==3:A(A.f,2)
    D+=(8,3,2,0,0)[y]
   A(W,D,x)
   if not y:
    aO=(ar+Q+P*z)/2
    if any(H(aO,B[3])<F+B[3][3]+E for B in L[Z+1:]):
     for y,v in O(A.d[:c],1):v[(x+1)//2,[1,3]]-=aK*t(h*y/f(A.d))**2
  C=Y(A.e());X-=f(C);q=yield C
  if(o:=du(J,q,Q+(P-aj)*z-ai*bl,27))and p(o[0]>32)>G:n(u,Q+.7*P*z-ap*bl)
def du(f,h,g,a):
 b,c=(bc(i)-a//2 for i in ah(*g))
 if 0<=b<=bf-a and 0<=c<=480-a:e=d.s_[c:c+a,b:b+a];return o(dd(f[e],h[e]),2),b,c
eb=lambda bm,b:e(a(ca([bm]+bM(b))))
def er(e,k,bm,q):
 a=j([e*C(e*k[0],.17,.34),-.215,.172]);b=cV(d.r_[a[:2]+ax,0]);i=j([b[1],-b[0],0]);l=[]
 for c in i,-i:
  g=[]
  for o,p in(aU,29),(.74,16):
   f=-t(o)*b-[0,0,r(o)];m=bX(e,a,f,q*c,G)
   if not m:break
   s,u=ah(*a+(2*k[3]+ai)*c+ac*f)
   if not(26<s<614 and 26<u<454):break
   n(g,(m,a,c,f,p))
  else:
   if(bk:=eb(bm,g))<h:n(l,(bk,g))
 return bj(l)
def cN(n,p,i,u=m):
 d=j([2*p+af,v*n-bs]if n<1.8*p else[2*p+aB,v*n-E])
 if not i:return*d,.0
 g,o=i[c][:2]
 if f(i)>1:
  h,s=i[0][:2];e=o-s
  if(t:=e@e)>Z:
   b=(h-g)@e/t;r,l,x=(.037,ai,ap)if u else(ao,bh,.032);w=g-h+b*e
   if a(b)>r and(y:=l*l-w@w)>0:b-=cc(b)*k(a(b),cq(y/t))
   q=(g+h+b*(o+s))/2
   if a(b)<=r and U(g-h+b*e)<=l+1e-12 and U(q-d)<x:return*q,b
 if not u:return*(d if U(o)>.8 else d+C(g-d,-ac,ac)),.0
def dG(S,Q,W,T,bm,R,O=(),f=b):
 y,z,o,p=Q;j,E,q=R;p=p*W;V=y+z*o;H=o+[0,0,.39];D=F(q,.6*j);x=[]
 for m,k in cp((ar,aK,0,-aK,-ar,-.48,-.64),(0,aK,ar,.48,.64,.8,.96,1.08,1.2,-aK,-ar)):
  d,a=cn(k,p,t(m)*o-[0,0,r(m)]);d=cn(D,d,cg(d,a))[0];K=V-j*d-E*a-q*cg(d,a);L,I,i=[K+B*H for B in(.047,0,-.03)];g=bG((bX(S,P,a,T*d,J),M)for P,J,M in((L,G,38),(I,G,15),(i,G,u),(i-ap*a,v,u)))
  if not g or(bk:=eb(bm,g))>h:continue
  w=(m-.35)**2+.4*k*k+aU*bk
  if f and y[2]<f[0][2]:s=i-(f[0]+f[1]*f[2]);w+=50*e(0,an-U(s-C(s@a,ae,.174)*a))
  A=i+l*j*d+ac*a
  for N in O:w+=15*e(0,.115-U(A-N))
  g.insert(c,(g[-2][0][:6]+[v],8));n(x,(w,g))
 return bj(x)
def dB(b,c,d):a,e=ab(c,d);return b@j([a,e+I,0*a-s])
def dF(P,O,V,u=b):
 c,m,N,z=P;w=j([2*V+E,v*O-ai]);f=[];m,D,g=bF(c);y=[R(c),bC(dc(c,(3,3),.7),35,al),bC(c,55,110),bC(D,50,al),bC(g,40,al)];G,x,r,B=32,-bz,140,al
 if u is not b:t=o(dd(u,c),2);y.extend([t>20,t>40,g>165,g>be,g>195,D>190]);G,x,r,B=40,-ae,120,65
 for S in y:
  for J,X,Y,h,d in bE(S,i):
   q=L(J,i)
   if k(h,d)<5 or e(h,d)>G or q<.3*h*d:continue
   p=dB(N,X+(h-1)*l,Y+(d-1)*l)
   if a(p[2])<aU:continue
   H=p[:2]/p[2];C=z[:2]-H*z[2];K,M=C-w
   if-.042<K<aD and x<M<.043:n(f,(C,H,q))
 def F(Q):A,m,I=Q;return aR(U(T-A)<aW for T,*m in f)+aE*k(I,r)-U(A-w)*B
 if f:
  s=e(f,key=F)
  if(W:=F(s))>-l:return*s[:2],W
def eo(c,p,u,r,k,l):
 if not(t:=du(p,u,r+k.T@c,72)):return c
 o,y,z=t
 for f in aZ(o>20,i):
  if L(f,i)<=0 or q.pointPolygonTest(f,(36,36),m)<0:continue
  v,w=f[:,0].T;j=dB(k,v+y,w+z)
  if d.min(a(j[2]))<aU:continue
  s=l[:2,b]+j[:2]*(c[2]-l[2])/j[2];n,n,e=dM(s.T-c[:2],1000,40)
  if e[40,40]>=8:break
  g,h=dk(e-.2*bn(*d.indices(e.shape)-40))[3]
  if e[h,g]>=7 and x(g-40,h-40)<=7:return c[0]+ad*(g-40),c[1]+ad*(h-40),c[2]
 return c
def cQ(f,d,g,e=m,a=m):
 for b in aZ(f,a,e):
  if L(b,a)>=d:yield bH(bx(b,g),c if a else-90.)
def ee(D,E):
 U=b
 for q,z,n,f,Z in bE(o(E,2)<65,m,i):
  if z>50 and n+Z<225 and 28<f<90 and 42<Z<110 and B<L(q)/(f*Z)<.34:z=q[:,0];U=Q(*p(z[z[:,1]>n+Z-6],0),aC)+[0,-.028]
 T=dt(E)
 if U is b or T is b:return
 W=0
 for g,f,Z,V in cQ(d.all(E>[184,110,78],2),800,aC):
  if x(*g-U)<=bp and G<f<.205 and bp<Z<aU and a(V)<h/4:U,W=g+ao*M(V)[1],V;break
 k=m
 if w(c,T)>.462:
  _=j([-.106,-aL]);l=j([0,1])
  for H,I,Y,F,O in(T,.115,.29,v,22),(T,aD,.29,v,11),(T,aD,.29,K,8),(T-[0,bz],.098,.18,K,15),(_,.098,0,K,23),(_,aE,0,K,9),(_,aE,0,v,7),(_,.098,0,v,8):z=J(1,H,I,l,F,Y,i)if Y else aa(1,*H,I,A,F);D(z,O,1)
  z=J(c,_,y,l,.67,0,i);P=at*aI[0]+v*j(z),aI[1]
  if N:=D.i((),0,P):
   E=yield N;T=dt(E)
   if T is b or w(c,T)>.465:return(yield D.e())
   k=i
 def C(H,I,R,F,O,S=0):D(J(c,H,I,M(S)[1],F,R,i),O,c)
 C(T,y,0,.67,14 if k else 24);C(T,.019,0,.61,u);C(T,.019,0,y,u);C(T,.053,0,y,9);e=M(W)[1]
 for V in bY(58):g=T*(1-V)+V*(U-.141*e);C(g,.053+.28*V+.029*t(h*V),V*h/2,y,1,V*W)
 Y=A-.19;s=ak*(.49-y)*r(Y)/4;C(U,.324,A,y,18,W);C(U-s*e,.305,Y,y,9,W);C(U+s*e,.303,Y,.49,7,W);C(U-X*e,.301,Y,.49,6,W);C(U-.152*e,.31,A,.49,13,W);N=D.e()
 if N or k:return(yield(N or D.e()))
def bX(s,p,d,h,g):
 k,l,u=dm(p)-[.3*s,-v,.1005]-.17395*dm(d);b=x(k,l)
 if b<ad:return
 b=cq(b*b-cf**2);f=F(-k,l)+F(cf,b);j,e=cD(f);a=F(-d[2],e@d);i=ds(bD(C(j@d,c,1)));m=r(a)*e-[0,0,t(a)];o=-t(a)*e-[0,0,r(a)];n=cn(i,j,m)[0];q=F(o@h,n@h);return bm(f,b-ac-.06775*r(a),u+.06775*t(a),a,q,g,i)
def dt(k):
 h=b
 for o,n,c in bw(k,900):
  m,a,d,j=df(c)
  if.56<d/j<1.55 and 63<=d<134 and n>218 and a+j>242:
   for e in c,c[c[:,0]<m+au*d]:
    a=D(e[:,1]);l=e[e[:,1]<a+8,0];g=p(l)
    if g<=m+av*d:break
   if z(l)<8:continue
   i=az(R(k)[a:a+30,bc(g)])[0]
   if f(i):h=Q(g,a+p(i),X)
 return h
def dv(q,x=b,p=b):
 y=(D(q,2)>126)&(z(q,2)<68);y[:147]=m
 for f,s,t,r,v in bE(y):
  if L(f)>1280 and 65<r<120 and 143<t<205 and 235<s<405:
   A,d,e,g=bH(bx(f,.061,0))
   if.152<d<.225 and e>=.094 and a(g)<=h/4:x=j(A),M(g)[1],d,e
 if not p:
  o=[]
  for f,s,t,r,v in bE(aH(bC(q,155,310),2)):
   if not(37<=v<=95 and r<=89 and 370<s<555 and 135<t<294):continue
   C,d,e,g=bH(bx(f,Y,0),90)
   if not aJ<d<.175 or e<aC:continue
   c=aN(g)
   if c[1]<0:c=-c
   i=T(c);w=-i;u=Q(*f[:,0].T+l,ag);B=(k(u@w)+.027)*w+(k(u@c)+.068)*c;n(o,(a(d-.128)+a(e-Z),B+bh*c-bs*i,i))
  if o:p=bj(o)[1:]
 return x,p
def dX(B,E):
 k,Y=dv(E);q=yield from ee(B,E)
 if q is not b:k,Y=dv(q,k,Y)
 if not k or not Y:return
 _,Q,w,Z=k;q=_+l*Z*Q;s=.105;B(aa(1,*q+bp*Q,.233,0,K),23,1)
 for v,P in O(N(-at,A,32)):
  k=t(P);p=q-s*k*Q+W*Q;k=.081+s*r(P)+.042*e(0,-k);R=aa(1,*p,k,0,K)
  if not v:B(R,8,1)
  B(R,2,1)
 p=q-s*Q+W*Q-.032*Q
 for C,g in(.088,K),(.169,ar):
  R=aa(1,*p,C,0,g)
  if R:B(R,14,1)
 if I:=B.e():E=yield I
 k=(D(E,2)>155)&(z(E,2)<60)
 for q,s,k,P in cQ(k,1850,.082,i):
  if.8*w<s<1.15*w and.109<k<.17 and x(*q-_)<aT:_,Q,Z=j(q),M(P)[1],k;break
 else:return
 U=Z/2-ay;V=_-U*Q;H,G=Y;S=j([-1.,0]);n=j([-aS,-.211]);d=n-U*S;m=n+U*S;y=J(1,d-.032*S,aL,S,.58);R=aI[1];k=V-ap*Q;v=J(c,k,K,Q,.49);f=J(c,m+aE*S,aL,-S,.56)
 if not(y and v and f)or a(v[3])>2:return
 B((v,R),19);B((J(c,k,.074,Q,.49),R),9);B((J(c,V,.074,Q,.49),R),14);B((J(c,V,.074,Q,K),R),10)
 for T in bY(21,.092):B((J(c,V,.074+T,Q,K),R),1)
 for T in N(0,1,48)[1:]:P=bu(T);X=cV((1-P)*Q-P*S);o=(V+U*Q)*(1-P)+n*P-U*X;B((J(c,o,aL,X,K),R+bu(e(0,2*T-1))*(y-R)),1)
 k=J(c,m,aL,-S,K);B((k,J(1,d,aL,S,.57)),u);R=J(1,d,aL,S,br);B((k,R),9);B((J(c,m,aL,-S,.56),R),7);B((f,R),8)
 for P in bY(54):X=cV((1-P*P)*S+P*P*G);k=P*h/2;o=d*(1-P)+H*P-P*.047*r(k)*X-[0,.023*t(h*P)];B((f+P*(aI[0]-f),J(1,o,aL+.027*P+aD*t(P*h),X,br,k)),1)
 def F(C,g,L):B((aI[0],J(1,H,C,G,g,A)),L)
 F(.193,br,6);C=Z-aW
 for T in bY(21,C-.193):F(.193+T,br,1)
 F(C,bd,9);F(.194,bd,8);yield B.i()
def eD(G,H):
 v=eE(H)
 if not v:return
 g=bV(H,234,208,49);c=em(H);w=d.bincount(c[g])[1:]
 if not f(w)or o(w)<be:return
 T,U=az(g&(c==1+w.argmax()));T=Q(U+l,T+l,bP).T;w=_(-.6,.61,ai);A=j([d.cos(w),d.sin(w)]).T@T;g=a(p(d.exp(A*(2j*h/.027)),1));S=g.argmax()
 if g[S]<aq:return
 N=w[S];O,x=M(N);g=c_(A[S],ai)+bs;w=x@T[:,a(A[S]-g)<.0055]
 if f(w)<=50 or z(w)<=bq:return
 V=g*O+(c_(w,.99)-ae)*x;Y,P,y,F,n=v;A,D=M(P);w=m
 for q in y,-y:
  g=Y+q*A;T,U=ed(H,V,O,x,q<0,w)
  if T is b:return
  c=Q(*ah(*T,bP),.122);v=c if w else T
  for r,J,w in[(i,at,v),(i,.7,v),(i,.7,c),(m,.59,c),(i,.82,v),(i,.92,v)]:
   c=g,D,P,F,N,w,r,J;T=d_(*c,0,U)
   if T:break
  else:return
  w=not r;R,v,t=T;U=yield G.i(R);Z=.0
  if r:
   v=yield G.i(v);U,T=bt(d.rint(ah(*g-.052*D,F+ao)),bg)
   if u<=U<628 and 18<=T<462:
    c,S=az(bV(v[T-18:T+18,U-u:U+u],211,160,20))
    if f(S)>=20:
     v=o(c);v=Q(U-11.5+p(S[c>=v-2]),T-18.5+v)+ax;g=g+ax;U=v@A
     if a(U)>=B:
      c=s-F;U=C(g@A/U,(c-.043)/s,(c-aj)/s);U=(U*v-g)@D;Z=C(-.052-U,-E,W);v=((c-ao)/s*v-g)@D
      if y>.028 and v<-.062 and v+Z<-ae:Z=k(-.051-v,.03)
  else:v,v,t=d_(*c,eF(U))or T;G.c(v)
  v=t(Z)
  if not v and Z>W:v=t(W)
  H=yield G.e(v or t(0))
  if not r:continue
  K=Y+(q+ag)*A;g=bV(H,220,be,24);S,c=bt(d.rint(ah(*K+aC*D,F+bA)),bg)
  if g[c-3:c+4,S-4:S+5].sum()<32:continue
  T,U=az(g);g=Q(U+l,T+l,F+ap)-Y-q*A;v=g@D
  if((a(g@A)<.023)&(v>aC)&(v<bp)).sum()<=60:continue
  L=[(aC,.129,0,at,27),(aC,bA,0,at,20),(aC,bA,0,B,15),(aC,bA,0,B,5),(.023,bP,0,B,19),(bN,.109,l,B,24),(bN,ao,l,B,26),(bN,ao,l,I,14),(bN,.121,l,I,18)]
  for J in.35,l,au:
   T=bG((ch(1,K+N*D,F+O,D,A,J+R,aN),P)for N,O,R,aN,P in L)
   if T:H=yield G.e(T,1);break
 J,w,v=.79,.049,0
 if n<aU:J,n,w,v=1.16,.122,.066,.038
 T=Y-n*D
 for S,F in ci(.228,w,54,36):
  if S>=54 and v:g=(S-53)/36;T=Y-(n+v*k(1,3*g))*D;F=w+(.228-w)*e(0,1.5*g-l)
  G(ch(1,T,F,D,A,J,aK),28 if S==0 else 5 if S in(53,54)else 1,1)
 yield G.e()
def eA(O,N):
 z=bR(eG(N))
 if not(L:=bj((-(d+X*j),a,b,d,l)for a,b,d,l,I,j in z if d>e(G,4*I)and l<.8*I)):return
 q,a,b,d,l=L
 if not(M:=bj((-j,g,h,i)for g,h,i,K,q,j in z if K>1.5*l and i<av*d and H((g,h),(a,b))>bq)):return
 q,g,h,i=M;f=1 if a>0 else c;s,p=w(f,(a,b)),w(f,(g,h))
 if k(s,p)<.2:return
 u=aG(1.8*l);o=d-ap;x=.3*f;C=[(a-.07*(a-x)/s,b-.07*(b+v)/s,o,1,22,0),(a,b,o,1,14,0),(a,b,o,u,15,0),(a,b,o+i+Y,u,30,0)]
 for B,R in ci(0,1,81,61):m=bu(R,-f*2.52);A=ds(.073*t(m)/p);y=F(h+v,g-x)+A;J=i+bo+d*e(0,r(m))**2-ap*r(m);E=p*r(A);n(C,(x+E*r(y),E*t(y)-v,J,u,35 if not B else 21 if B==81 else 1,m))
 D=[bk(f,*Q,1.5707)for Q in C];yield O.i(D+[(j,P)for(j,q),P in am(D[3::c],(30,24,11,11))],f)
def dW(s,j):
 b='bowls'in s.j;h=bR(dw(j)if b else aY(j))[:3]
 if f(h)!=3:return
 c=aO(h);u=.95*c if b else 0
 def n(a,m):return a[0],a[1]-m
 def t(a,m=u):return e(dL(n(a,m),n(d,.95*d[2])if m else d)for d in h)
 g=k(h,key=lambda a:(t(a,0),a[1]));w=t(g)
 if w>(at if b else l):
  x=1+b;E,B,I=e(cT([(x*m,F,G)for F,G,m in h],x*c,u))
  if not b or E>=aE and t(B)<w-.075:g=B
 r=f(g)!=2
 if r:h.remove(g)
 z=1+r
 for y,a in O(V(h,key=lambda a:-a[1]),r):
  if b:C,p,D=bd*c,ad,(aw,.072,.096)[y];o=*n(a,.95*a[2]),C,A;q=*n(g,u),C+D,A
  else:p=c;o=*a[:2],aS,0;q=*g[:2],an+y*c,0
  if v:=s.k(o,q,p):
   j=yield v
   if z:
    for d in dw(j,i)if b else cH(j):
     if H(d,a)<c and H(d,g)>1.2*c:
      o=*n(d,.94*d[2]if b else 0),.44*c if b else aA,A
      if v:=s.k(o,q,p if b else p*.87):j=yield v;z-=1
      break
def ef(f):
 m=c
 for p,l in cp((-.145,-.205,-.28,-.105,-.31),(0,-.041,.041)):
  j=[(t*.118+l,p)for t in S(-2,3)];g=k(dx(h,f[d+1:],f[d][0])for d,h in O(j[:c]));g=k(Z,g)-3*e(0,ay-g);o=[cG(i[1:],h)for i,h in am(f,j)];g-=aC*aR(o)+G*a(p+aq)+.2*a(l)
  if g>m:n,r,m=j,o,g
 s=[(i[0],*h)for i,h in am(f,n)];return n,[e(cT(s[:d]+f[d+1:],f[d][0]))[1]if q else b for d,q in O(r)]
def dr(E,l):
 m='number'in E.j
 if m:j=cP(l);d=V(ek(l,j),reverse=i);J=[b]*f(j)
 else:
  d=V(dy(l))
  if f(d)!=5:return
  j,J=ef(d)
 if f(d)!=f(j):return
 for(g,Q,R,n,c,P),z,I in am(d,j,J):
  r=Q,R,n,c
  if H(r,z)<aA:continue
  M=C(c,-.38,.38)if m and g!=7 and.61<a(c)<1.18 else c;u=*z,n+bh,M;N=1.55 if m else 1.37 if g>.078 else 1;L=not m and n<.84*g;q=L and g>bB
  for h in[(*I,n+aW,c),u]if I else[u]:
   D=.07 if m else.152 if q else bP
   if L and not q:
    A,B=r[:2];o,p=h[0]-A,h[1]-B
    for G,s,t,*S in d:
     s,t=s-A,t-B;y=(s*o+t*p)/e(ad,o*o+p*p)
     if G>bB and ap<y<.95 and x(s-y*o,t-y*p)<.57*(g+G)+aB:D=.152
   if not(O:=E.k(r,h,P,D,N,v if q else.24,6 if q else 26)):break
   l=yield O
   if h!=u:
    def K(F):return H(F[1:],h)+a(g-F[0])
    w=k(dy(l,i),key=K,default=b)
    if not w or K(w)>.067:break
    r=*w[1:3],n,c
def ei(g):
 a=ec(g);c=yield a.e()
 for j,d in[('stack',dW),('arrange',dr),('fold',ej),('t-shaped',ew),('pour',eA),('into the box',ex),('broom',eC),('mugs',el),('toaster',eD),('laptop',dX)]:
  if g.startswith(j)if d in(dW,dr)else j in g:
   if d==dX:a.g=8
   k=d(a,c);c=b
   while i:
    try:e=k.send(c)
    except db:break
    if e is b:break
    for h in S(0,f(e),a.g):c=yield e[h:h+a.g]
   break
 yield a.i((),0,cA)
def policy(rgb,instruction,memory):
 if memory is b:memory=ei(instruction.lower());rgb=b
 try:return memory.send(rgb),memory
 except db:return[],b
