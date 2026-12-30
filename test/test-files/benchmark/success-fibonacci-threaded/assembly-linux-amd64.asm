	.att_syntax
	.file	"source.spice"
	.text
	.prefalign	4, .Lfunc_end0, nop     # -- Begin function _Z3fibi
	.type	_Z3fibi,@function
_Z3fibi:                                # @_Z3fibi
	.cfi_startproc
# %bb.0:
	pushq	%r14
	.cfi_def_cfa_offset 16
	pushq	%rbx
	.cfi_def_cfa_offset 24
	pushq	%rax
	.cfi_def_cfa_offset 32
	.cfi_offset %rbx, -24
	.cfi_offset %r14, -16
	movl	$1, %ebx
	cmpl	$3, %edi
	jl	.LBB0_4
# %bb.1:                                # %if.exit.L5.preheader
	movl	%edi, %r14d
	decl	%r14d
	xorl	%ebx, %ebx
	.p2align	4
.LBB0_2:                                # %if.exit.L5
                                        # =>This Inner Loop Header: Depth=1
	movl	%r14d, %edi
	callq	_Z3fibi
	addl	%eax, %ebx
	leal	-2(%r14), %eax
	incl	%r14d
	cmpl	$5, %r14d
	movl	%eax, %r14d
	jae	.LBB0_2
# %bb.3:                                # %common.ret.loopexit
	incl	%ebx
.LBB0_4:                                # %common.ret
	movl	%ebx, %eax
	addq	$8, %rsp
	.cfi_def_cfa_offset 24
	popq	%rbx
	.cfi_def_cfa_offset 16
	popq	%r14
	.cfi_def_cfa_offset 8
	retq
.Lfunc_end0:
	.size	_Z3fibi, .Lfunc_end0-_Z3fibi
	.cfi_endproc
                                        # -- End function
	.globl	main                            # -- Begin function main
	.prefalign	4, .Lfunc_end1, nop
	.type	main,@function
main:                                   # @main
	.cfi_startproc
# %bb.0:                                # %for.body.L14
	pushq	%r15
	.cfi_def_cfa_offset 16
	pushq	%r14
	.cfi_def_cfa_offset 24
	pushq	%rbx
	.cfi_def_cfa_offset 32
	subq	$128, %rsp
	.cfi_def_cfa_offset 160
	.cfi_offset %rbx, -32
	.cfi_offset %r14, -24
	.cfi_offset %r15, -16
	movq	%rsp, %rbx
	movl	$8, %esi
	movq	%rbx, %rdi
	callq	_ZN6VectorI6ThreadE4ctorEm@PLT
	leaq	.Lstr(%rip), %rdi
	callq	puts@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rbx, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%rbx, %rdi
	xorl	%esi, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.1:                                # %if.exit.L21
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$1, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.2:                                # %if.exit.L21.1
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$2, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.3:                                # %if.exit.L21.2
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$3, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.4:                                # %if.exit.L21.3
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$4, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.5:                                # %if.exit.L21.4
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$5, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.6:                                # %if.exit.L21.5
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$6, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_8
# %bb.7:                                # %if.exit.L21.6
	leaq	56(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %r14
	movq	%r14, %rdi
	callq	_ZN6Thread4dtorEv@PLT
	leaq	_Z15lambda.L15C33.0v(%rip), %rsi
	movq	%r14, %rdi
	xorl	%edx, %edx
	xorl	%ecx, %ecx
	callq	_ZN6Thread4ctorEPFvE@PLT
	movq	%rsp, %r15
	movq	%r15, %rdi
	movq	%r14, %rsi
	callq	_ZN6VectorI6ThreadE8pushBackERK6Thread@PLT
	movq	%r15, %rdi
	movl	$7, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread3runEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	je	.LBB1_11
.LBB1_8:                                # %if.then.L21
	leaq	56(%rsp), %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %rdi
	callq	_ZN6Thread4dtorEv@PLT
.LBB1_9:                                # %common.ret
	movl	$1, %ebx
.LBB1_10:                               # %common.ret
	movq	%rsp, %rdi
	callq	_ZN6VectorI6ThreadE4dtorEv@PLT
	movl	%ebx, %eax
	addq	$128, %rsp
	.cfi_def_cfa_offset 32
	popq	%rbx
	.cfi_def_cfa_offset 24
	popq	%r14
	.cfi_def_cfa_offset 16
	popq	%r15
	.cfi_def_cfa_offset 8
	retq
.LBB1_11:                               # %if.exit.L21.7
	.cfi_def_cfa_offset 160
	leaq	56(%rsp), %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	80(%rsp), %rdi
	callq	_ZN6Thread4dtorEv@PLT
	movq	%rsp, %rdi
	xorl	%esi, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.12:                               # %if.exit.L26
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$1, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.13:                               # %if.exit.L26.1
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$2, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.14:                               # %if.exit.L26.2
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$3, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.15:                               # %if.exit.L26.3
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$4, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.16:                               # %if.exit.L26.4
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$5, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.17:                               # %if.exit.L26.5
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$6, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	jne	.LBB1_19
# %bb.18:                               # %if.exit.L26.6
	leaq	32(%rsp), %rbx
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	movq	%rsp, %rdi
	movl	$7, %esi
	callq	_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj@PLT
	movq	%rbx, %rdi
	movq	%rax, %rsi
	callq	_ZN6Thread4joinEv@PLT
	movq	%rbx, %rdi
	callq	_ZN6ResultIbE5isErrEv@PLT
	testb	%al, %al
	je	.LBB1_20
.LBB1_19:                               # %if.then.L26
	leaq	32(%rsp), %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	jmp	.LBB1_9
.LBB1_20:                               # %if.exit.L26.7
	leaq	32(%rsp), %rdi
	callq	_ZN6ResultIbE4dtorEv@PLT
	leaq	.Lprintf.str.2(%rip), %rdi
	xorl	%ebx, %ebx
	xorl	%eax, %eax
	callq	printf@PLT
	jmp	.LBB1_10
.Lfunc_end1:
	.size	main, .Lfunc_end1-main
	.cfi_endproc
                                        # -- End function
	.prefalign	4, .Lfunc_end2, nop     # -- Begin function _Z15lambda.L15C33.0v
	.type	_Z15lambda.L15C33.0v,@function
_Z15lambda.L15C33.0v:                   # @_Z15lambda.L15C33.0v
	.cfi_startproc
# %bb.0:
	pushq	%rax
	.cfi_def_cfa_offset 16
	movl	$30, %edi
	callq	_Z3fibi
	leaq	.Lprintf.str.1(%rip), %rdi
	movl	%eax, %esi
	xorl	%eax, %eax
	popq	%rcx
	.cfi_def_cfa_offset 8
	jmp	printf@PLT                      # TAILCALL
.Lfunc_end2:
	.size	_Z15lambda.L15C33.0v, .Lfunc_end2-_Z15lambda.L15C33.0v
	.cfi_endproc
                                        # -- End function
	.type	.Lprintf.str.1,@object          # @printf.str.1
	.section	.rodata.str1.4,"aMS",@progbits,1
	.p2align	2, 0x0
.Lprintf.str.1:
	.asciz	"Thread returned with result: %d\n"
	.size	.Lprintf.str.1, 33

	.type	.Lprintf.str.2,@object          # @printf.str.2
	.p2align	2, 0x0
.Lprintf.str.2:
	.asciz	"Program finished"
	.size	.Lprintf.str.2, 17

	.type	.Lstr,@object                   # @str
	.section	.rodata.str1.1,"aMS",@progbits,1
.Lstr:
	.asciz	"Starting all threads ..."
	.size	.Lstr, 25

	.ident	"spice version dev (https://github.com/spicelang/spice)"
	.section	".note.GNU-stack","",@progbits
