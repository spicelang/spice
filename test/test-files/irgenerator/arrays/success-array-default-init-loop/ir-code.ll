; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Frame = type { i32, double, ptr }
%struct.Plain = type { i32, double }

@0 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@1 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@2 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@printf.str.0 = private unnamed_addr constant [9 x i8] c"Sum: %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %frames = alloca [40 x %struct.Frame], align 8
  %names = alloca [20 x ptr], align 8
  %zeros = alloca [50 x i32], align 4
  %plains = alloca [30 x %struct.Plain], align 8
  %few = alloca [3 x %struct.Frame], align 8
  %sum = alloca i32, align 4
  %i = alloca i32, align 4
  %i8 = alloca i32, align 4
  %i9 = alloca i32, align 4
  %i10 = alloca i32, align 4
  br label %array.init.head

array.init.head:                                  ; preds = %array.init.body, %0
  %array.init.idx = phi i64 [ 0, %0 ], [ %array.init.next, %array.init.body ]
  %array.init.cond = icmp ult i64 %array.init.idx, 40
  br i1 %array.init.cond, label %array.init.body, label %array.init.exit

array.init.body:                                  ; preds = %array.init.head
  %array.init.item = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i64 %array.init.idx
  store %struct.Frame { i32 7, double 1.500000e+00, ptr @0 }, ptr %array.init.item, align 8
  %array.init.next = add i64 %array.init.idx, 1
  br label %array.init.head

array.init.exit:                                  ; preds = %array.init.head
  br label %array.init.head1

array.init.head1:                                 ; preds = %array.init.body4, %array.init.exit
  %array.init.idx2 = phi i64 [ 0, %array.init.exit ], [ %array.init.next6, %array.init.body4 ]
  %array.init.cond3 = icmp ult i64 %array.init.idx2, 20
  br i1 %array.init.cond3, label %array.init.body4, label %array.init.exit7

array.init.body4:                                 ; preds = %array.init.head1
  %array.init.item5 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i64 %array.init.idx2
  store ptr @1, ptr %array.init.item5, align 8
  %array.init.next6 = add i64 %array.init.idx2, 1
  br label %array.init.head1

array.init.exit7:                                 ; preds = %array.init.head1
  call void @llvm.memset.p0.i64(ptr align 4 %zeros, i8 0, i64 200, i1 false)
  call void @llvm.memset.p0.i64(ptr align 8 %plains, i8 0, i64 480, i1 false)
  store [3 x %struct.Frame] [%struct.Frame { i32 7, double 1.500000e+00, ptr @2 }, %struct.Frame { i32 7, double 1.500000e+00, ptr @2 }, %struct.Frame { i32 7, double 1.500000e+00, ptr @2 }], ptr %few, align 8
  store i32 0, ptr %sum, align 4
  store i32 0, ptr %i, align 4
  br label %for.head.L24

for.head.L24:                                     ; preds = %for.tail.L24, %array.init.exit7
  %1 = load i32, ptr %i, align 4
  %2 = icmp ult i32 %1, 40
  br i1 %2, label %for.body.L24, label %for.exit.L24

for.body.L24:                                     ; preds = %for.head.L24
  %3 = load i32, ptr %i, align 4
  %4 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %3
  %id.addr = getelementptr inbounds %struct.Frame, ptr %4, i64 0, i32 0
  %5 = load i32, ptr %id.addr, align 4
  %6 = icmp ne i32 %5, 7
  br i1 %6, label %lor.exit.L25C12, label %lor.1.L25C12

lor.1.L25C12:                                     ; preds = %for.body.L24
  %7 = load i32, ptr %i, align 4
  %8 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %7
  %ratio.addr = getelementptr inbounds %struct.Frame, ptr %8, i64 0, i32 1
  %9 = load double, ptr %ratio.addr, align 8
  %10 = fcmp one double %9, 1.500000e+00
  br i1 %10, label %lor.exit.L25C12, label %lor.2.L25C12

lor.2.L25C12:                                     ; preds = %lor.1.L25C12
  %11 = load i32, ptr %i, align 4
  %12 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %11
  %name.addr = getelementptr inbounds %struct.Frame, ptr %12, i64 0, i32 2
  %13 = load ptr, ptr %name.addr, align 8
  %14 = getelementptr inbounds i8, ptr %13, i32 0
  %15 = load i8, ptr %14, align 1
  %16 = icmp ne i8 %15, 0
  br label %lor.exit.L25C12

lor.exit.L25C12:                                  ; preds = %lor.2.L25C12, %lor.1.L25C12, %for.body.L24
  %lor_phi = phi i1 [ %6, %for.body.L24 ], [ %10, %lor.1.L25C12 ], [ %16, %lor.2.L25C12 ]
  br i1 %lor_phi, label %if.then.L25, label %if.exit.L25

if.then.L25:                                      ; preds = %lor.exit.L25C12
  ret i32 1

if.exit.L25:                                      ; preds = %lor.exit.L25C12
  br label %for.tail.L24

for.tail.L24:                                     ; preds = %if.exit.L25
  %17 = load i32, ptr %i, align 4
  %18 = add i32 %17, 1
  store i32 %18, ptr %i, align 4
  br label %for.head.L24

for.exit.L24:                                     ; preds = %for.head.L24
  store i32 0, ptr %i8, align 4
  br label %for.head.L29

for.head.L29:                                     ; preds = %for.tail.L29, %for.exit.L24
  %19 = load i32, ptr %i8, align 4
  %20 = icmp ult i32 %19, 20
  br i1 %20, label %for.body.L29, label %for.exit.L29

for.body.L29:                                     ; preds = %for.head.L29
  %21 = load i32, ptr %i8, align 4
  %22 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i32 %21
  %23 = load ptr, ptr %22, align 8
  %24 = getelementptr inbounds i8, ptr %23, i32 0
  %25 = load i8, ptr %24, align 1
  %26 = icmp ne i8 %25, 0
  br i1 %26, label %if.then.L30, label %if.exit.L30

if.then.L30:                                      ; preds = %for.body.L29
  ret i32 2

if.exit.L30:                                      ; preds = %for.body.L29
  br label %for.tail.L29

for.tail.L29:                                     ; preds = %if.exit.L30
  %27 = load i32, ptr %i8, align 4
  %28 = add i32 %27, 1
  store i32 %28, ptr %i8, align 4
  br label %for.head.L29

for.exit.L29:                                     ; preds = %for.head.L29
  store i32 0, ptr %i9, align 4
  br label %for.head.L34

for.head.L34:                                     ; preds = %for.tail.L34, %for.exit.L29
  %29 = load i32, ptr %i9, align 4
  %30 = icmp ult i32 %29, 50
  br i1 %30, label %for.body.L34, label %for.exit.L34

for.body.L34:                                     ; preds = %for.head.L34
  %31 = load i32, ptr %i9, align 4
  %32 = getelementptr inbounds [50 x i32], ptr %zeros, i64 0, i32 %31
  %33 = load i32, ptr %32, align 4
  %34 = load i32, ptr %sum, align 4
  %35 = add i32 %34, %33
  store i32 %35, ptr %sum, align 4
  br label %for.tail.L34

for.tail.L34:                                     ; preds = %for.body.L34
  %36 = load i32, ptr %i9, align 4
  %37 = add i32 %36, 1
  store i32 %37, ptr %i9, align 4
  br label %for.head.L34

for.exit.L34:                                     ; preds = %for.head.L34
  store i32 0, ptr %i10, align 4
  br label %for.head.L37

for.head.L37:                                     ; preds = %for.tail.L37, %for.exit.L34
  %38 = load i32, ptr %i10, align 4
  %39 = icmp ult i32 %38, 30
  br i1 %39, label %for.body.L37, label %for.exit.L37

for.body.L37:                                     ; preds = %for.head.L37
  %40 = load i32, ptr %i10, align 4
  %41 = getelementptr inbounds [30 x %struct.Plain], ptr %plains, i64 0, i32 %40
  %a.addr = getelementptr inbounds %struct.Plain, ptr %41, i64 0, i32 0
  %42 = load i32, ptr %i10, align 4
  %43 = getelementptr inbounds [30 x %struct.Plain], ptr %plains, i64 0, i32 %42
  %b.addr = getelementptr inbounds %struct.Plain, ptr %43, i64 0, i32 1
  %44 = load double, ptr %b.addr, align 8
  %45 = fptosi double %44 to i32
  %46 = load i32, ptr %a.addr, align 4
  %47 = add i32 %46, %45
  %48 = load i32, ptr %sum, align 4
  %49 = add i32 %48, %47
  store i32 %49, ptr %sum, align 4
  br label %for.tail.L37

for.tail.L37:                                     ; preds = %for.body.L37
  %50 = load i32, ptr %i10, align 4
  %51 = add i32 %50, 1
  store i32 %51, ptr %i10, align 4
  br label %for.head.L37

for.exit.L37:                                     ; preds = %for.head.L37
  %52 = getelementptr inbounds [3 x %struct.Frame], ptr %few, i64 0, i32 2
  %id.addr11 = getelementptr inbounds %struct.Frame, ptr %52, i64 0, i32 0
  %53 = load i32, ptr %id.addr11, align 4
  %54 = icmp ne i32 %53, 7
  br i1 %54, label %if.then.L40, label %if.exit.L40

if.then.L40:                                      ; preds = %for.exit.L37
  ret i32 3

if.exit.L40:                                      ; preds = %for.exit.L37
  %55 = load i32, ptr %sum, align 4
  %56 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %55)
  ret i32 0
}

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: write)
declare void @llvm.memset.p0.i64(ptr writeonly captures(none), i8, i64, i1 immarg) #1

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nocallback nofree nosync nounwind willreturn memory(argmem: write) }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
