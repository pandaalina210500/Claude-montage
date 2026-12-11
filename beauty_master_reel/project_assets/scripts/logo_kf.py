KF=[(0.00,99,895,163,931),(1.50,99,895,161,931),(2.50,86,888,151,925),(2.75,77,881,146,918),
    (3.00,67,872,138,911),(3.25,51,859,122,901),(3.50,36,844,98,885),(3.625,27,843,81,879),(3.75,15,839,54,874),
    (3.875,1,834,80,872),(4.00,1,828,70,868),(4.125,1,820,58,861),(4.25,1,822,50,857),(4.375,1,822,38,857),
    (4.50,1,822,28,857),(4.62,1,822,18,857)]
def lerp_expr(idx):
    # nested if expression: piecewise-linear over t
    e=str(KF[-1][idx])
    for i in range(len(KF)-2,-1,-1):
        t0,t1=KF[i][0],KF[i+1][0]; a,b=KF[i][idx],KF[i+1][idx]
        seg=f"({a}+({b}-({a}))*(t-{t0})/({t1-t0}))"
        e=f"if(lt(t\\,{t1})\\,{seg}\\,{e})"
    return e
def delogo(show=0):
    x=lerp_expr(1); y=lerp_expr(2); x2=lerp_expr(3); y2=lerp_expr(4)
    return f"delogo=x='{x}':y='{y}':w='({x2})-({x})':h='({y2})-({y})':show={show}:enable='lt(t,4.62)'"
if __name__=="__main__":
    import sys; print(delogo(int(sys.argv[1]) if len(sys.argv)>1 else 0))
