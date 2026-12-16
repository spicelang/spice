; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Frame = type { ptr, i64 }

@0 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@1 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@2 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@anon.string.0 = private unnamed_addr constant [81 x i8] c"Assertion failed: Condition 'frames[i].name != nil<string>' evaluated to false.\0A\00", align 4
@stderr = external local_unnamed_addr global ptr, align 8
@anon.string.1 = private unnamed_addr constant [75 x i8] c"Assertion failed: Condition 'frames[i].offset == 0ul' evaluated to false.\0A\00", align 4
@anon.string.2 = private unnamed_addr constant [75 x i8] c"Assertion failed: Condition 'names[i] != nil<string>' evaluated to false.\0A\00", align 4
@anon.string.3 = private unnamed_addr constant [73 x i8] c"Assertion failed: Condition 'few[2] != nil<string>' evaluated to false.\0A\00", align 4
@printf.str.0 = private unnamed_addr constant [9 x i8] c"Sum: %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %frames = alloca [40 x %struct.Frame], align 8
  %names = alloca [20 x ptr], align 8
  %zeros = alloca [50 x i32], align 4
  %few = alloca [3 x ptr], align 8
  %sum = alloca i32, align 4
  %i = alloca i32, align 4
  %i8 = alloca i32, align 4
  %i9 = alloca i32, align 4
  br label %array.init.head

array.init.head:                                  ; preds = %array.init.body, %0
  %array.init.idx = phi i64 [ 0, %0 ], [ %array.init.next, %array.init.body ]
  %array.init.cond = icmp ult i64 %array.init.idx, 40
  br i1 %array.init.cond, label %array.init.body, label %array.init.exit

array.init.body:                                  ; preds = %array.init.head
  %array.init.item = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i64 %array.init.idx
  store %struct.Frame { ptr @0, i64 0 }, ptr %array.init.item, align 8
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
  store [50 x i32] zeroinitializer, ptr %zeros, align 4
  store [3 x ptr] [ptr @2, ptr @2, ptr @2], ptr %few, align 8
  store i32 0, ptr %sum, align 4
  store i32 0, ptr %i, align 4
  br label %for.head.L16

for.head.L16:                                     ; preds = %for.tail.L16, %array.init.exit7
  %1 = load i32, ptr %i, align 4
  %2 = icmp ult i32 %1, 40
  br i1 %2, label %for.body.L16, label %for.exit.L16

for.body.L16:                                     ; preds = %for.head.L16
  %3 = load i32, ptr %i, align 4
  %4 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %3
  %name.addr = getelementptr inbounds %struct.Frame, ptr %4, i64 0, i32 0
  %5 = load ptr, ptr %name.addr, align 8
  %6 = call i1 @_Z10isRawEqualPKcPKc(ptr %5, ptr null)
  %7 = xor i1 %6, true
  br i1 %7, label %assert.exit.L17, label %assert.then.L17, !prof !5

assert.then.L17:                                  ; preds = %for.body.L16
  %8 = load ptr, ptr @stderr, align 8
  %9 = call i32 (ptr, ptr, ...) @fprintf(ptr %8, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

assert.exit.L17:                                  ; preds = %for.body.L16
  %10 = load i32, ptr %i, align 4
  %11 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %10
  %offset.addr = getelementptr inbounds %struct.Frame, ptr %11, i64 0, i32 1
  %12 = load i64, ptr %offset.addr, align 8
  %13 = icmp eq i64 %12, 0
  br i1 %13, label %assert.exit.L18, label %assert.then.L18, !prof !5

assert.then.L18:                                  ; preds = %assert.exit.L17
  %14 = load ptr, ptr @stderr, align 8
  %15 = call i32 (ptr, ptr, ...) @fprintf(ptr %14, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

assert.exit.L18:                                  ; preds = %assert.exit.L17
  br label %for.tail.L16

for.tail.L16:                                     ; preds = %assert.exit.L18
  %16 = load i32, ptr %i, align 4
  %17 = add i32 %16, 1
  store i32 %17, ptr %i, align 4
  br label %for.head.L16

for.exit.L16:                                     ; preds = %for.head.L16
  store i32 0, ptr %i8, align 4
  br label %for.head.L20

for.head.L20:                                     ; preds = %for.tail.L20, %for.exit.L16
  %18 = load i32, ptr %i8, align 4
  %19 = icmp ult i32 %18, 20
  br i1 %19, label %for.body.L20, label %for.exit.L20

for.body.L20:                                     ; preds = %for.head.L20
  %20 = load i32, ptr %i8, align 4
  %21 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i32 %20
  %22 = load ptr, ptr %21, align 8
  %23 = call i1 @_Z10isRawEqualPKcPKc(ptr %22, ptr null)
  %24 = xor i1 %23, true
  br i1 %24, label %assert.exit.L21, label %assert.then.L21, !prof !5

assert.then.L21:                                  ; preds = %for.body.L20
  %25 = load ptr, ptr @stderr, align 8
  %26 = call i32 (ptr, ptr, ...) @fprintf(ptr %25, ptr @anon.string.2)
  call void @exit(i32 1)
  unreachable

assert.exit.L21:                                  ; preds = %for.body.L20
  br label %for.tail.L20

for.tail.L20:                                     ; preds = %assert.exit.L21
  %27 = load i32, ptr %i8, align 4
  %28 = add i32 %27, 1
  store i32 %28, ptr %i8, align 4
  br label %for.head.L20

for.exit.L20:                                     ; preds = %for.head.L20
  store i32 0, ptr %i9, align 4
  br label %for.head.L23

for.head.L23:                                     ; preds = %for.tail.L23, %for.exit.L20
  %29 = load i32, ptr %i9, align 4
  %30 = icmp ult i32 %29, 50
  br i1 %30, label %for.body.L23, label %for.exit.L23

for.body.L23:                                     ; preds = %for.head.L23
  %31 = load i32, ptr %i9, align 4
  %32 = getelementptr inbounds [50 x i32], ptr %zeros, i64 0, i32 %31
  %33 = load i32, ptr %32, align 4
  %34 = load i32, ptr %sum, align 4
  %35 = add i32 %34, %33
  store i32 %35, ptr %sum, align 4
  br label %for.tail.L23

for.tail.L23:                                     ; preds = %for.body.L23
  %36 = load i32, ptr %i9, align 4
  %37 = add i32 %36, 1
  store i32 %37, ptr %i9, align 4
  br label %for.head.L23

for.exit.L23:                                     ; preds = %for.head.L23
  %38 = getelementptr inbounds [3 x ptr], ptr %few, i64 0, i32 2
  %39 = load ptr, ptr %38, align 8
  %40 = call i1 @_Z10isRawEqualPKcPKc(ptr %39, ptr null)
  %41 = xor i1 %40, true
  br i1 %41, label %assert.exit.L26, label %assert.then.L26, !prof !5

assert.then.L26:                                  ; preds = %for.exit.L23
  %42 = load ptr, ptr @stderr, align 8
  %43 = call i32 (ptr, ptr, ...) @fprintf(ptr %42, ptr @anon.string.3)
  call void @exit(i32 1)
  unreachable

assert.exit.L26:                                  ; preds = %for.exit.L23
  %44 = load i32, ptr %sum, align 4
  %45 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %44)
  ret i32 0
}

declare i1 @_Z10isRawEqualPKcPKc(ptr, ptr)

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #2

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #3

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree }
attributes #2 = { cold noreturn nounwind }
attributes #3 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1048575, i32 1}
