; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Frame = type { i32, double, ptr }

@printf.str.0 = private unnamed_addr constant [9 x i8] c"Sum: %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %frames = alloca [40 x %struct.Frame], align 8
  %names = alloca [20 x ptr], align 8
  %zeros = alloca [50 x i32], align 4
  %few = alloca [3 x %struct.Frame], align 8
  %sum = alloca i32, align 4
  %i = alloca i32, align 4
  %i1 = alloca i32, align 4
  %i2 = alloca i32, align 4
  br label %array.init.head

array.init.head:                                  ; preds = %array.init.body, %0
  %array.init.idx = phi i64 [ 0, %0 ], [ %array.init.next, %array.init.body ]
  %array.init.cond = icmp ult i64 %array.init.idx, 40
  br i1 %array.init.cond, label %array.init.body, label %array.init.exit

array.init.body:                                  ; preds = %array.init.head
  %array.init.item = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i64 %array.init.idx
  store %struct.Frame { i32 7, double 1.500000e+00, ptr null }, ptr %array.init.item, align 8
  %array.init.next = add i64 %array.init.idx, 1
  br label %array.init.head

array.init.exit:                                  ; preds = %array.init.head
  store [20 x ptr] zeroinitializer, ptr %names, align 8
  store [50 x i32] zeroinitializer, ptr %zeros, align 4
  store [3 x %struct.Frame] [%struct.Frame { i32 7, double 1.500000e+00, ptr null }, %struct.Frame { i32 7, double 1.500000e+00, ptr null }, %struct.Frame { i32 7, double 1.500000e+00, ptr null }], ptr %few, align 8
  store i32 0, ptr %sum, align 4
  store i32 0, ptr %i, align 4
  br label %for.head.L17

for.head.L17:                                     ; preds = %for.tail.L17, %array.init.exit
  %1 = load i32, ptr %i, align 4
  %2 = icmp ult i32 %1, 40
  br i1 %2, label %for.body.L17, label %for.exit.L17

for.body.L17:                                     ; preds = %for.head.L17
  %3 = load i32, ptr %i, align 4
  %4 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %3
  %id.addr = getelementptr inbounds %struct.Frame, ptr %4, i64 0, i32 0
  %5 = load i32, ptr %id.addr, align 4
  %6 = icmp ne i32 %5, 7
  br i1 %6, label %lor.exit.L18C12, label %lor.1.L18C12

lor.1.L18C12:                                     ; preds = %for.body.L17
  %7 = load i32, ptr %i, align 4
  %8 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %7
  %ratio.addr = getelementptr inbounds %struct.Frame, ptr %8, i64 0, i32 1
  %9 = load double, ptr %ratio.addr, align 8
  %10 = fcmp one double %9, 1.500000e+00
  br i1 %10, label %lor.exit.L18C12, label %lor.2.L18C12

lor.2.L18C12:                                     ; preds = %lor.1.L18C12
  %11 = load i32, ptr %i, align 4
  %12 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %11
  %name.addr = getelementptr inbounds %struct.Frame, ptr %12, i64 0, i32 2
  %13 = load ptr, ptr %name.addr, align 8
  %14 = call i1 @_Z10isRawEqualPKcPKc(ptr %13, ptr null)
  %15 = xor i1 %14, true
  br label %lor.exit.L18C12

lor.exit.L18C12:                                  ; preds = %lor.2.L18C12, %lor.1.L18C12, %for.body.L17
  %lor_phi = phi i1 [ %6, %for.body.L17 ], [ %10, %lor.1.L18C12 ], [ %15, %lor.2.L18C12 ]
  br i1 %lor_phi, label %if.then.L18, label %if.exit.L18

if.then.L18:                                      ; preds = %lor.exit.L18C12
  ret i32 1

if.exit.L18:                                      ; preds = %lor.exit.L18C12
  br label %for.tail.L17

for.tail.L17:                                     ; preds = %if.exit.L18
  %16 = load i32, ptr %i, align 4
  %17 = add i32 %16, 1
  store i32 %17, ptr %i, align 4
  br label %for.head.L17

for.exit.L17:                                     ; preds = %for.head.L17
  store i32 0, ptr %i1, align 4
  br label %for.head.L22

for.head.L22:                                     ; preds = %for.tail.L22, %for.exit.L17
  %18 = load i32, ptr %i1, align 4
  %19 = icmp ult i32 %18, 20
  br i1 %19, label %for.body.L22, label %for.exit.L22

for.body.L22:                                     ; preds = %for.head.L22
  %20 = load i32, ptr %i1, align 4
  %21 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i32 %20
  %22 = load ptr, ptr %21, align 8
  %23 = call i1 @_Z10isRawEqualPKcPKc(ptr %22, ptr null)
  %24 = xor i1 %23, true
  br i1 %24, label %if.then.L23, label %if.exit.L23

if.then.L23:                                      ; preds = %for.body.L22
  ret i32 2

if.exit.L23:                                      ; preds = %for.body.L22
  br label %for.tail.L22

for.tail.L22:                                     ; preds = %if.exit.L23
  %25 = load i32, ptr %i1, align 4
  %26 = add i32 %25, 1
  store i32 %26, ptr %i1, align 4
  br label %for.head.L22

for.exit.L22:                                     ; preds = %for.head.L22
  store i32 0, ptr %i2, align 4
  br label %for.head.L27

for.head.L27:                                     ; preds = %for.tail.L27, %for.exit.L22
  %27 = load i32, ptr %i2, align 4
  %28 = icmp ult i32 %27, 50
  br i1 %28, label %for.body.L27, label %for.exit.L27

for.body.L27:                                     ; preds = %for.head.L27
  %29 = load i32, ptr %i2, align 4
  %30 = getelementptr inbounds [50 x i32], ptr %zeros, i64 0, i32 %29
  %31 = load i32, ptr %30, align 4
  %32 = load i32, ptr %sum, align 4
  %33 = add i32 %32, %31
  store i32 %33, ptr %sum, align 4
  br label %for.tail.L27

for.tail.L27:                                     ; preds = %for.body.L27
  %34 = load i32, ptr %i2, align 4
  %35 = add i32 %34, 1
  store i32 %35, ptr %i2, align 4
  br label %for.head.L27

for.exit.L27:                                     ; preds = %for.head.L27
  %36 = getelementptr inbounds [3 x %struct.Frame], ptr %few, i64 0, i32 2
  %id.addr3 = getelementptr inbounds %struct.Frame, ptr %36, i64 0, i32 0
  %37 = load i32, ptr %id.addr3, align 4
  %38 = icmp ne i32 %37, 7
  br i1 %38, label %if.then.L30, label %if.exit.L30

if.then.L30:                                      ; preds = %for.exit.L27
  ret i32 3

if.exit.L30:                                      ; preds = %for.exit.L27
  %39 = load i32, ptr %sum, align 4
  %40 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %39)
  ret i32 0
}

declare i1 @_Z10isRawEqualPKcPKc(ptr, ptr)

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
