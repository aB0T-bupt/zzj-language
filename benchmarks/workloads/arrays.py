def main():
    a=[]
    i=0
    while i<1000:
        a.append(i)
        i=i+1
    total=0
    i=0
    while i<len(a):
        total=total+a[i]
        i=i+1
    print(total)

if __name__ == "__main__":
    main()
